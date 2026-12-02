# Zotero Quick Open

A global search box for Zotero on macOS. Press a hotkey from any app, type part of a title or author, and press Return to open the paper's PDF in a Zotero reader tab. Modifier keys copy a Chicago-style citation instead.

It needs no Zotero plugin: it uses Zotero's local API for search and the `zotero://open-pdf/` link to open the PDF.

## Requirements

- macOS, with Zotero 10 or later running
- [Alfred](https://www.alfredapp.com/) with the Powerpack (for the workflow; see below for a Shortcuts alternative)
- Python 3 (the macOS system Python works once Xcode Command Line Tools are installed)
- In Zotero: **Settings → Advanced → "Allow other applications on this computer to communicate with Zotero"** must be ticked

## Install

1. Download [`Zotero-Quick-Open.alfredworkflow`](https://github.com/ortutt/zotero-quick-open/raw/main/dist/Zotero-Quick-Open.alfredworkflow) and double-click it.
2. If nothing happens when you trigger it, open the workflow in Alfred, click the **[x]** button and set the `python` variable to the output of `which python3` in Terminal.

## Use

| Key | Action |
|---|---|
| `⌥⌘Z` (or type `z` in Alfred) | Open the search box. The hotkey can be changed in the workflow. |
| `↩` | Open the best PDF attachment in a Zotero tab. If the item has no PDF, it is selected in Zotero. |
| `⌘↩` | Copy the Chicago reference-list entry (rich text, so italics survive pasting into Word, Pages or Notes) |
| `⌥↩` | Copy the Chicago in-text citation, e.g. (Smith 2021) |

Your own library and any group libraries are searched.

## Settings (environment variables in the workflow)

| Variable | Default | Meaning |
|---|---|---|
| `ZOTERO_STYLE` | `chicago-author-date` | Citation style. Use `chicago-note-bibliography` for footnote style, or any style installed in Zotero. |
| `ZOTERO_QMODE` | `titleCreatorYear` | Set to `everything` to include full-text search (slower). |
| `ZOTERO_LIMIT` | `15` | Number of results. |
| `ZOTERO_GROUPS` | `1` | Set to `0` to search only your personal library. |
| `ZOTERO_RICH` | `1` | Set to `0` to copy citations as plain text only. |

## Without Alfred

`zotero_quick_open.py` also works on its own, for example from an Apple Shortcut:

```
python3 zotero_quick_open.py list "opposition"    # lines: <ref><TAB><label>
python3 zotero_quick_open.py open "users/0:ABCD1234"
python3 zotero_quick_open.py bib "users/0:ABCD1234"
python3 zotero_quick_open.py cite "users/0:ABCD1234"
python3 zotero_quick_open.py test-rich            # check rich-text clipboard copying
```

A Shortcut can chain: Ask for Input → Run Shell Script (`list`) → Choose from List → Run Shell Script (`open`).

## Troubleshooting

- *"Local API disabled"*: tick the Zotero setting above.
- *"Zotero is not running"*: start Zotero.
- *Search box vanishes immediately*: the Python path is wrong, or macOS is asking you to install developer tools. Set the `python` variable as described above.
- *Citations paste without italics*: run `python3 zotero_quick_open.py test-rich` and check the output.

Tested on one macOS setup with Zotero 10. No warranty; see `LICENSE`.
