# Dupe Scan

Dupe Scan finds files with identical content, even when their names or extensions
differ. Use it to review duplicate downloads, photos, or backups before doing
your own cleanup. It never edits, moves, or deletes files.

It scans a folder recursively, groups files by size, and hashes only files with
same-size candidates. It reads files in chunks and compares their SHA-256 hashes.
It skips symbolic links inside the scan folder and counts hard links to the same
file once on filesystems that provide inode identifiers.

## Install

Requires Python 3.10 or later. There are no runtime dependencies.

```sh
git clone https://github.com/Suman-Kar/dupe-scan.git
cd dupe-scan
python -m pip install .
```

You can also run the script directly from the repository with
`python dupe_scan.py`.

## Use

```sh
dupe-scan "./Downloads"
dupe-scan "./photo backups" --json > duplicates.json
```

On macOS or Linux, use `dupe-scan "$HOME/Downloads"` for your Downloads folder.
On Windows, give the full folder path or run the tool from the folder with
`dupe-scan .`.

A text report looks like this:

```text
2,048 bytes each (2 files)
  'backup/photo.jpg'
  'photo copy.jpg'
```

Paths in the report are relative to the scanned folder. Groups are ordered
largest first. JSON output is an array of groups with `size_bytes` and `files`
fields.

The exit status is `0` for a completed scan, `1` if an error made the report
partial, and `2` for invalid input. Errors go to standard error. Scan a quiet
folder when possible, since files can change during the scan.

## Contribute

Open a GitHub issue for bugs or suggestions. Include your OS, Python version
and a short example that reproduces the issue. For a pull request, fork the repo,
create a branch, and run the tests before opening it.

```sh
python -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
