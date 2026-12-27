#!/usr/bin/python3
"""
Downloads the Astronomy Picture of the Day (https://science.nasa.gov/apod/) into a folder.
Each file name starts with a sortable YYYYMMDD date. Also removes the pictures from days
more than 100 days ago.
"""
from __future__ import annotations

import contextlib
import datetime
import http.client
import json
import logging
import os
import re
import shutil
import tempfile
import urllib.parse
import urllib.request
from typing import NamedTuple

TODAY = datetime.datetime.now().astimezone().date()
CHNG_DELTA = datetime.timedelta(days=1)
FILE_BASE = '/Users/rgant/Pictures/APOD'
API_URL = 'https://science.nasa.gov/wp-json/wp/v2/image-article'
TIMEOUT = 60  # seconds


def cleanup_old_files() -> datetime.date:
    """Clean up the older files, find the newest file."""

    os.makedirs(FILE_BASE, exist_ok=True)

    cutoff_date = TODAY - CHNG_DELTA * 100
    most_recent = cutoff_date

    # Only regular files with a valid YYYYMMDD- prefix count as downloaded images.
    name_regex = re.compile(r'^(\d{4})(\d{2})(\d{2})-')
    with os.scandir(FILE_BASE) as files:
        for entry in files:
            name_match = name_regex.match(entry.name)
            if not name_match or not entry.is_file(follow_symlinks=False):
                continue
            try:
                file_date = datetime.date.fromisoformat('-'.join(name_match.groups()))
            except ValueError:
                continue

            if file_date < cutoff_date:
                os.remove(entry.path)
            elif file_date > most_recent:
                most_recent = file_date

    return most_recent


class Article(NamedTuple):
    """An APOD day with an image to download."""

    file_name: str
    image_url: str


def _parse_article(item: object) -> Article | None:
    """
    Return the APOD image in an API item.

    If the item has no image to download, return None.
    """
    # The `image-article` post type also holds articles that are not APOD.
    if not isinstance(item, dict) or not str(item.get('slug', '')).startswith('apod-'):
        return None
    logger = logging.getLogger(__name__)
    link = item.get('link')

    try:
        # The post date is the APOD date, for example `2026-09-30T00:05:00`.
        file_date = datetime.date.fromisoformat(str(item['date'])[:10]).strftime('%Y%m%d')
    except (KeyError, ValueError):
        logger.warning('No date for %s', link)
        return None

    # A video day has a featured image too: a placeholder or a still frame.
    content = item.get('content')
    rendered = str(content.get('rendered', '')) if isinstance(content, dict) else ''
    if '<video' in rendered or '<iframe' in rendered:
        logger.info('Video for %s: %s', file_date, link)
        return None

    featured = item.get('featured_image')
    file_url = str(featured.get('file', '')) if isinstance(featured, dict) else ''
    if not file_url:
        logger.warning('No image for %s: %s', file_date, link)
        return None

    # `file` points at the `dynamicimage` service, which sends a copy 1280 pixels wide.
    # The same path under `content/dam` sends the original file.
    image_url = file_url.replace('/dynamicimage/assets/', '/content/dam/', 1)
    img_file_nm = urllib.parse.unquote(
        os.path.basename(urllib.parse.urlsplit(image_url).path)
    )
    return Article(f'{file_date}-{img_file_nm}', image_url)


def _fetch_articles(after: datetime.date) -> list[Article]:
    """
    Return the APOD images published after the ``after`` date, oldest first.

    If a page fails, return the images from the pages before it. They are oldest
    first, so the next run continues from the newest one.
    """
    logger = logging.getLogger(__name__)
    articles: list[Article] = []
    page = 1
    total_pages = 1
    while page <= total_pages:
        query = urllib.parse.urlencode({
            'after': f'{after.isoformat()}T23:59:59',
            'orderby': 'date',
            'order': 'asc',
            'per_page': 100,
            'page': page,
        })
        try:
            response: http.client.HTTPResponse
            with urllib.request.urlopen(f'{API_URL}?{query}', timeout=TIMEOUT) as response:
                total_pages = int(response.headers.get('X-WP-TotalPages', '1'))
                items: object = json.load(response)
        except (OSError, http.client.HTTPException, ValueError) as e:
            logger.warning('Article list page %d retrieval failed: %r', page, e)
            break
        if not isinstance(items, list):
            logger.warning('Article list page %d is not a list', page)
            break
        articles.extend(article for article in map(_parse_article, items) if article)
        page += 1
    return articles


def _download(article: Article) -> None:
    """Save the image of an article. A failed download leaves no partial file."""
    # The temporary name does not start with a date, so `cleanup_old_files` ignores it.
    fd, tmp_path = tempfile.mkstemp(dir=FILE_BASE, prefix='.download-')
    try:
        with os.fdopen(fd, 'wb') as tmp_file, urllib.request.urlopen(
            article.image_url, timeout=TIMEOUT
        ) as response:
            shutil.copyfileobj(response, tmp_file)
            # `http.client` gives no error when the server sends fewer bytes than
            # `Content-Length`. `length` holds the count of bytes not received.
            if response.length:
                raise http.client.IncompleteRead(b'', response.length)
        # `mkstemp` makes the file private to the owner.
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, os.path.join(FILE_BASE, article.file_name))
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(tmp_path)


def get_latest_images(curr_date: datetime.date) -> None:
    """Download the APOD image for each day after ``curr_date``."""
    logger = logging.getLogger(__name__)

    for article in _fetch_articles(curr_date):
        logger.info('REQUEST: %r', article.image_url)
        logger.info('OUTPUT: %r', article.file_name)
        try:
            _download(article)
        except (OSError, http.client.HTTPException, ValueError):
            logger.exception(
                'Image retrieval failed for %s: %s', article.file_name, article.image_url
            )


def main() -> None:
    """
    First, cleanup old files in the FILE_BASE directory. Then download any new images from APOD
    website.
    """
    curr_date = cleanup_old_files()
    get_latest_images(curr_date)


if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s %(levelname)s %(message)s')#level=logging.INFO)
    main()
