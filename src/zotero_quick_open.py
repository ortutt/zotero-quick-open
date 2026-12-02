#!/usr/bin/env python3
"""Search Zotero from outside Zotero and open the PDF in a Zotero reader tab.

Uses Zotero's local API (http://localhost:23119/api/) for search and the
zotero://open-pdf/ URL scheme to open the attachment. No Zotero plugin needed.

Requires: Zotero running, and Settings > Advanced > "Allow other applications
on this computer to communicate with Zotero" enabled.

Modes
  search <query>   Alfred Script Filter JSON
  list <query>     plain lines "ref<TAB>label" (for Apple Shortcuts etc.)
  open <ref>       open the best PDF for ref, e.g. "users/0:ABCD1234"
                   (if env zq_action is "bib" or "cite", copy a citation instead)
  bib <ref>        copy the Chicago bibliography entry to the clipboard
  cite <ref>       copy the Chicago in-text citation to the clipboard
  test-rich        self-test of rich-text clipboard copying

Env: ZOTERO_RICH=0 disables rich-text (italics) copying. ZOTERO_STYLE (default chicago-author-date; use chicago-note-bibliography
for footnote style).
"""
import html
import re
import tempfile
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("ZOTERO_BASE", "http://localhost:23119/api")
LIMIT = int(os.environ.get("ZOTERO_LIMIT", "15"))
# titleCreatorYear is fast; "everything" also searches full text (slower).
QMODE = os.environ.get("ZOTERO_QMODE", "titleCreatorYear")
STYLE = os.environ.get("ZOTERO_STYLE", "chicago-author-date")
SEARCH_GROUPS = os.environ.get("ZOTERO_GROUPS", "1") != "0"


class ZoteroError(Exception):
    pass


def get(path, **params):
    url = f"{BASE}/{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "zotero-quick-open/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 403:
            raise ZoteroError(
                "Local API disabled: tick 'Allow other applications on this "
                "computer to communicate with Zotero' in Zotero > Settings > Advanced"
            )
        raise ZoteroError(f"Zotero returned HTTP {e.code}")
    except (urllib.error.URLError, ConnectionError, TimeoutError):
        raise ZoteroError("Zotero is not running (or the local API is unreachable)")


def libraries():
    libs = ["users/0"]
    if SEARCH_GROUPS:
        try:
            libs += [f"groups/{g['id']}" for g in get("users/0/groups")]
        except ZoteroError:
            pass
    return libs


def search(query):
    results = []
    for lib in libraries():
        items = get(f"{lib}/items/top", q=query, qmode=QMODE, limit=LIMIT,
                    sort="dateModified", direction="desc")
        for it in items:
            d = it.get("data", {})
            if d.get("itemType") == "note":
                continue
            meta = it.get("meta", {})
            results.append({
                "ref": f"{lib}:{it['key']}",
                "title": d.get("title") or d.get("filename") or "(untitled)",
                "who": meta.get("creatorSummary", ""),
                "year": (meta.get("parsedDate") or "")[:4],
                "venue": d.get("publicationTitle") or d.get("publisher") or "",
                "has_att": d.get("itemType") == "attachment" or meta.get("numChildren", 0) > 0,
            })
    return results[:LIMIT]


def subtitle(r):
    bits = [" ".join(x for x in (r["who"], f"({r['year']})" if r["year"] else "") if x), r["venue"]]
    s = " · ".join(b for b in bits if b)
    return s if r["has_att"] else (s + " · no attachment").strip(" ·")


def cmd_search(query):
    query = query.strip()
    if not query:
        out = {"items": [{"title": "Search Zotero…", "subtitle": "Type part of a title, author or year",
                          "valid": False}]}
    else:
        try:
            rs = search(query)
            items = [{
                "uid": r["ref"], "title": r["title"], "subtitle": subtitle(r),
                "arg": r["ref"], "autocomplete": r["title"],
                "text": {"copy": r["title"]},
                "variables": {"zq_action": "open"},
                "mods": {
                    "cmd": {"valid": True, "arg": r["ref"],
                            "subtitle": "↩ copy Chicago reference-list entry",
                            "variables": {"zq_action": "bib"}},
                    "alt": {"valid": True, "arg": r["ref"],
                            "subtitle": "↩ copy Chicago in-text citation",
                            "variables": {"zq_action": "cite"}},
                },
            } for r in rs]
            out = {"items": items or [{"title": "No results", "subtitle": query, "valid": False}]}
        except ZoteroError as e:
            out = {"items": [{"title": "Zotero search failed", "subtitle": str(e), "valid": False}]}
    json.dump(out, sys.stdout)


def cmd_list(query):
    for r in search(query):
        print(f"{r['ref']}\t{r['title']} — {subtitle(r)}")


def best_pdf(lib, key):
    item = get(f"{lib}/items/{key}")["data"]
    if item["itemType"] == "attachment":
        return key if item.get("contentType") == "application/pdf" else None
    kids = get(f"{lib}/items/{key}/children")
    pdfs = [k for k in kids if k["data"].get("itemType") == "attachment"
            and k["data"].get("contentType") == "application/pdf"]
    # Prefer real files over bare links; otherwise keep Zotero's ordering.
    pdfs.sort(key=lambda k: k["data"].get("linkMode") == "linked_url")
    return pdfs[0]["key"] if pdfs else None


def plain(markup):
    text = re.sub(r"<br\s*/?>", " ", markup)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


SET_CLIPBOARD_JS = """
function run(argv) {
  ObjC.import('AppKit');
  var d = argv[0];
  function s(f) {
    return $.NSString.stringWithContentsOfFileEncodingError(d + '/' + f, $.NSUTF8StringEncoding, null);
  }
  var pb = $.NSPasteboard.generalPasteboard;
  // JXA exposes zero-argument methods as properties on some macOS versions
  if (typeof pb.clearContents === 'function') { pb.clearContents(); } else { pb.clearContents; }
  pb.setStringForType(s('plain.txt'), 'public.utf8-plain-text');
  pb.setStringForType(s('doc.html'), 'public.html');
  var rtf = $.NSData.dataWithContentsOfFile(d + '/doc.rtf');
  if (rtf && rtf.length > 0) pb.setDataForType(rtf, 'public.rtf');
  return 'ok';
}
"""


def copy_rich(markup, text):
    """Put plain text, HTML and RTF on the clipboard so italics survive pasting."""
    inner = re.sub(r"</?div[^>]*>", "", markup).strip()
    doc = f'<meta charset="utf-8"><p>{inner}</p>'
    rtf = subprocess.run(
        ["textutil", "-convert", "rtf", "-format", "html", "-encoding", "UTF-8",
         "-stdin", "-stdout"],
        input=doc.encode("utf-8"), capture_output=True, check=True).stdout
    with tempfile.TemporaryDirectory() as d:
        for name, data in (("plain.txt", text.encode("utf-8")),
                           ("doc.html", doc.encode("utf-8")), ("doc.rtf", rtf),
                           ("set.js", SET_CLIPBOARD_JS.encode("utf-8"))):
            with open(os.path.join(d, name), "wb") as f:
                f.write(data)
        subprocess.run(["osascript", "-l", "JavaScript", os.path.join(d, "set.js"), d],
                       check=True, capture_output=True)


def describe(e):
    err = getattr(e, "stderr", None)
    if isinstance(err, bytes):
        err = err.decode("utf-8", "replace")
    return " ".join(str((err or e)).split())[:200]


def notify(msg):
    msg = msg.replace("\\", " ").replace('"', "'")
    subprocess.run(["osascript", "-e",
                    f'display notification "{msg}" with title "Zotero Quick Open"'],
                   check=False)


def cmd_test_rich():
    """Terminal self-test: puts an italic sample on the clipboard, shows any error."""
    try:
        copy_rich('Smith, Jane. 2021. Title. <i>Journal Name</i> 1 (2): 3.',
                  "Smith, Jane. 2021. Title. Journal Name 1 (2): 3.")
        print("OK: now paste into Word/Notes. 'Journal Name' should be italic.")
    except Exception as e:
        print("Rich copy failed:", describe(e))


def cmd_copy(ref, kind):
    lib, key = ref.rsplit(":", 1)
    data = get(f"{lib}/items/{key}", include="bib,citation", style=STYLE)
    markup = data.get("bib" if kind == "bib" else "citation", "")
    text = plain(markup)
    if not text:
        raise ZoteroError("Zotero returned no citation for this item")
    note = "Copied (rich text)"
    try:
        if os.environ.get("ZOTERO_RICH", "1") == "0":
            raise RuntimeError("rich copy disabled")
        copy_rich(markup, text)
    except Exception as e:  # fall back to plain text so the copy never fails
        subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)
        note = "Copied as plain text only: " + describe(e)
    notify(note)
    print(text)


def cmd_open(ref):
    action = os.environ.get("zq_action", "open")
    if action in ("bib", "cite"):
        return cmd_copy(ref, action)
    lib, key = ref.rsplit(":", 1)
    att = best_pdf(lib, key)
    scheme_lib = "library" if lib == "users/0" else lib
    if att:
        url = f"zotero://open-pdf/{scheme_lib}/items/{att}"
    else:
        url = f"zotero://select/{scheme_lib}/items/{key}"  # no PDF: reveal the item
    subprocess.run(["open", url], check=True)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    mode, arg = sys.argv[1], " ".join(sys.argv[2:])
    try:
        {"search": cmd_search, "list": cmd_list, "open": cmd_open,
         "test-rich": lambda a: cmd_test_rich(),
         "bib": lambda a: cmd_copy(a, "bib"),
         "cite": lambda a: cmd_copy(a, "cite")}[mode](arg)
    except KeyError:
        sys.exit(__doc__)
    except ZoteroError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
