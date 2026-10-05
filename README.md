# APOD Downloader

Download the Astronomy Picture of the Day every day, and keep only the images
from the last 100 days. The images go into a folder for a screensaver and wallpaper.

The script gets each image through the `science.nasa.gov` WordPress REST API.
It uses only the standard library, so the system `/usr/bin/python3` runs it.

## Install

1. Copy `apod_downloader.py` to `~/bin/`.
2. Make sure that `FILE_BASE` in the script names your image folder.
3. Copy `Library/LaunchAgents/name.robgant.apod_downloader.plist` to `~/Library/LaunchAgents/`.
4. Load the agent:

```sh
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/name.robgant.apod_downloader.plist
```

The script writes its log to `~/Library/Logs/apod_downloader.log`.

## Lint

The `pylint` configuration includes a spell check, which needs `enchant`:

```sh
brew install enchant
```

On an Apple silicon Mac, set the library path, or `pylint` fails with
`argument --spelling-dict: invalid choice: 'en_US' (choose from '')`:

```sh
export PYENCHANT_LIBRARY_PATH=/opt/homebrew/lib/libenchant-2.2.dylib
```

Install the linters with [uv](https://docs.astral.sh/uv/), then run them:

```sh
uv sync
uv run pylint apod_downloader.py
uv run ruff check apod_downloader.py
uv run mypy apod_downloader.py
```
