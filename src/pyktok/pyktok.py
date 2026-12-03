# -*- coding: utf-8 -*-
"""
Created on Thu Jul 14 14:06:01 2022

@author: freelon
"""

import asyncio
import json
import logging
import os
import random
import re
import time
from dataclasses import asdict, fields
from datetime import datetime
from pathlib import Path

import browser_cookie3
import numpy as np
import pandas as pd
import requests
from bs4 import BeautifulSoup
from TikTokApi import TikTokApi

from .metadata import VideoMetadata

logger = logging.getLogger(__name__)

global cookies
cookies = dict()

url_regex = "(?<=\.com/)(.+?)(?=\?|$)"
video_id_regex = "(?<=/video/)([0-9]+)"

ms_token = os.environ.get("ms_token", None)

headers = {
    "Accept-Encoding": "gzip, deflate, sdch",
    "Accept-Language": "en-US,en;q=0.8",
    "Upgrade-Insecure-Requests": "1",
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/56.0.2924.87 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Cache-Control": "max-age=0",
    "Connection": "keep-alive",
}
context_dict = {
    "viewport": {"width": 0, "height": 0},
    "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/88.0.4324.150 Safari/537.36",
}

runsb_rec = 'If pyktok does not operate as expected, you may find it helpful to run the \'specify_browser\' function. \'specify_browser\' takes as its sole argument a string representing a browser installed on your system, e.g. "chrome," "firefox," "edge," etc.'
runsb_err = 'No browser defined for cookie extraction. We strongly recommend you run \'specify_browser\', which takes as its sole argument a string representing a browser installed on your system, e.g. "chrome," "firefox," "edge," etc.'

logger.info(runsb_rec)


class BrowserNotSpecifiedError(Exception):
    def __init__(self):
        super().__init__(runsb_err)


def specify_browser(browser: str) -> None:
    global cookies
    cookies = getattr(browser_cookie3, browser)(domain_name=".tiktok.com")


def deduplicate_metadata(metadata_fn, video_df, dedup_field="video_id"):
    if os.path.exists(metadata_fn):
        metadata = pd.read_csv(metadata_fn, keep_default_na=False)
        combined_data = pd.concat([metadata, video_df])
        combined_data[dedup_field] = combined_data[dedup_field].astype(str)
    else:
        combined_data = video_df
    return combined_data.drop_duplicates(dedup_field)


def generate_data_row(video_obj: dict) -> pd.DataFrame:
    data_header = [
        "video_id",
        "video_timestamp",
        "video_duration",
        "video_locationcreated",
        "video_diggcount",
        "video_sharecount",
        "video_commentcount",
        "video_playcount",
        "video_description",
        "video_is_ad",
        "video_stickers",
        "author_username",
        "author_name",
        "author_followercount",
        "author_followingcount",
        "author_heartcount",
        "author_videocount",
        "author_diggcount",
        "author_verified",
        "poi_name",
        "poi_address",
        "poi_city",
    ]
    data_list = []
    data_list.append(video_obj["id"])
    try:
        ctime = video_obj["createTime"]
        data_list.append(datetime.fromtimestamp(int(ctime)).isoformat())
    except Exception:
        data_list.append("")
    try:
        data_list.append(video_obj["video"]["duration"])
    except Exception:
        data_list.append(np.nan)
    try:
        data_list.append(video_obj["locationCreated"])
    except Exception:
        data_list.append("")
    try:
        data_list.append(video_obj["stats"]["diggCount"])
    except Exception:
        data_list.append(np.nan)
    try:
        data_list.append(video_obj["stats"]["shareCount"])
    except Exception:
        data_list.append(np.nan)
    try:
        data_list.append(video_obj["stats"]["commentCount"])
    except Exception:
        data_list.append(np.nan)
    try:
        data_list.append(video_obj["stats"]["playCount"])
    except Exception:
        data_list.append(np.nan)
    try:
        data_list.append(video_obj["desc"])
    except Exception:
        data_list.append("")
    try:
        data_list.append(video_obj["isAd"])
    except Exception:
        data_list.append(False)
    try:
        video_stickers = []
        for sticker in video_obj["stickersOnItem"]:
            for text in sticker["stickerText"]:
                video_stickers.append(text)
        data_list.append(";".join(video_stickers))
    except Exception:
        data_list.append("")
    try:
        data_list.append(video_obj["author"]["uniqueId"])
    except Exception:
        try:
            data_list.append(video_obj["author"])
        except Exception:
            data_list.append("")
    try:
        data_list.append(video_obj["author"]["nickname"])
    except Exception:
        try:
            data_list.append(video_obj["nickname"])
        except Exception:
            data_list.append("")
    try:
        data_list.append(video_obj["authorStats"]["followerCount"])
    except Exception:
        data_list.append(np.nan)
    try:
        data_list.append(video_obj["authorStats"]["followingCount"])
    except Exception:
        data_list.append(np.nan)
    try:
        data_list.append(video_obj["authorStats"]["heartCount"])
    except Exception:
        data_list.append(np.nan)
    try:
        data_list.append(video_obj["authorStats"]["videoCount"])
    except Exception:
        data_list.append(np.nan)
    try:
        data_list.append(video_obj["authorStats"]["diggCount"])
    except Exception:
        data_list.append(np.nan)
    try:
        data_list.append(video_obj["author"]["verified"])
    except Exception:
        data_list.append(False)
    try:
        data_list.append(video_obj["poi"]["name"])
    except Exception:
        data_list.append("")
    try:
        data_list.append(video_obj["poi"]["address"])
    except Exception:
        data_list.append("")
    try:
        data_list.append(video_obj["poi"]["city"])
    except Exception:
        data_list.append("")
    data_row = pd.DataFrame(dict(zip(data_header, data_list)), index=[0])
    return data_row


# currently unused, but leaving it in case it's needed later
"""
def fix_tt_url(tt_url):
    if 'www.' not in tt_url.lower():
        url_parts = tt_url.split('://')
        fixed_url = url_parts[0] + '://www.' + url_parts[1]
        return fixed_url
    else:
        return tt_url
"""


def get_tiktok_json(video_url: str, browser_name: str | None = None) -> dict | None:
    if "cookies" not in globals() and browser_name is None:
        raise BrowserNotSpecifiedError
    global cookies
    if browser_name is not None:
        cookies = getattr(browser_cookie3, browser_name)(domain_name=".tiktok.com")
    tt = requests.get(video_url, headers=headers, cookies=cookies, timeout=20)
    # retain any new cookies that got set in this request
    cookies = tt.cookies
    soup = BeautifulSoup(tt.text, "html.parser")
    tt_script = soup.find("script", attrs={"id": "SIGI_STATE"})
    try:
        tt_json = json.loads(tt_script.string)
    except AttributeError:
        return
    return tt_json


def alt_get_tiktok_json(video_url: str, browser_name: str | None = None) -> dict | None:
    if "cookies" not in globals() and browser_name is None:
        raise BrowserNotSpecifiedError
    global cookies
    if browser_name is not None:
        cookies = getattr(browser_cookie3, browser_name)(domain_name=".tiktok.com")
    tt = requests.get(video_url, headers=headers, cookies=cookies, timeout=20)
    # retain any new cookies that got set in this request
    cookies = tt.cookies
    soup = BeautifulSoup(tt.text, "html.parser")
    tt_script = soup.find("script", attrs={"id": "__UNIVERSAL_DATA_FOR_REHYDRATION__"})
    try:
        tt_json = json.loads(tt_script.string)
    except AttributeError:
        logger.error(
            "The function encountered a downstream error and did not deliver any data, which happens periodically for various reasons. Please try again later."
        )
        return
    return tt_json


def save_tiktok(
    video_url: str,
    save_video: bool = True,
    save_metadata: bool = True,
    output_dir: str | os.PathLike = "output",
    browser_name: str | None = None,
) -> None:
    """Save a TikTok video and/or its metadata to output_dir/<username>/<video_id>.mp4 / .json"""
    if "cookies" not in globals() and browser_name is None:
        raise BrowserNotSpecifiedError
    if not save_video and not save_metadata:
        logger.warning(
            "Since save_video and save_metadata are both False, the program did nothing."
        )
        return

    tt_json = get_tiktok_json(video_url, browser_name)

    if tt_json is not None:
        video_id = list(tt_json["ItemModule"].keys())[0]
        data_slot = tt_json["ItemModule"][video_id]
        username = data_slot["author"]
        base_path = Path(output_dir) / username
        base_path.mkdir(parents=True, exist_ok=True)

        if save_video:
            if "imagePost" in tt_json["ItemModule"][video_id]:
                slidecount = 1
                for slide in tt_json["ItemModule"][video_id]["imagePost"]["images"]:
                    video_fn = base_path / f"{video_id}_slide_{slidecount}.jpeg"
                    tt_video_url = slide["imageURL"]["urlList"][0]
                    headers["referer"] = "https://www.tiktok.com/"
                    # include cookies with the video request
                    tt_video = requests.get(
                        tt_video_url,
                        allow_redirects=True,
                        headers=headers,
                        cookies=cookies,
                    )
                    with open(video_fn, "wb") as fn:
                        fn.write(tt_video.content)
                    slidecount += 1
            else:
                video_fn = base_path / f"{video_id}.mp4"
                try:
                    tt_video_url = tt_json["ItemModule"][video_id]["video"][
                        "downloadAddr"
                    ]
                except KeyError:
                    tt_video_url = tt_json["__DEFAULT_SCOPE__"]["webapp.video-detail"][
                        "itemInfo"
                    ]["itemStruct"]["video"]["downloadAddr"]
                headers["referer"] = "https://www.tiktok.com/"
                # include cookies with the video request
                tt_video = requests.get(
                    tt_video_url, allow_redirects=True, headers=headers, cookies=cookies
                )
                with open(video_fn, "wb") as fn:
                    fn.write(tt_video.content)
            logger.info("Saved video %s to %s", video_url, video_fn)

        if save_metadata:
            metadata_fn = base_path / f"{video_id}.json"
            with open(metadata_fn, "w", encoding="utf-8") as fn:
                json.dump(data_slot, fn, ensure_ascii=False, indent=2)
            logger.info("Saved metadata for video %s to %s", video_url, metadata_fn)

    else:
        tt_json = alt_get_tiktok_json(video_url, browser_name)
        if tt_json is None:
            return
        data_slot = tt_json["__DEFAULT_SCOPE__"]["webapp.video-detail"]["itemInfo"][
            "itemStruct"
        ]
        video_id = data_slot["id"]
        username = data_slot["author"]["uniqueId"]
        base_path = Path(output_dir) / username
        base_path.mkdir(parents=True, exist_ok=True)

        if save_video:
            video_fn = base_path / f"{video_id}.mp4"
            try:
                tt_video_url = tt_json["__DEFAULT_SCOPE__"]["webapp.video-detail"][
                    "itemInfo"
                ]["itemStruct"]["video"]["playAddr"]
                if tt_video_url == "":
                    raise
            except KeyError:
                tt_video_url = tt_json["__DEFAULT_SCOPE__"]["webapp.video-detail"][
                    "itemInfo"
                ]["itemStruct"]["video"]["downloadAddr"]
            headers["referer"] = "https://www.tiktok.com/"
            # include cookies with the video request
            tt_video = requests.get(
                tt_video_url, allow_redirects=True, headers=headers, cookies=cookies
            )
            with open(video_fn, "wb") as fn:
                fn.write(tt_video.content)
            logger.info("Saved video %s to %s", video_url, video_fn)

        if save_metadata:
            metadata_fn = base_path / f"{video_id}.json"
            with open(metadata_fn, "w", encoding="utf-8") as fn:
                json.dump(data_slot, fn, ensure_ascii=False, indent=2)
            logger.info("Saved metadata for video %s to %s", video_url, metadata_fn)


def collate_metadata(
    output_dir: str | os.PathLike = "output", metadata_fn: str | None = None
) -> pd.DataFrame:
    """Read all <username>/<video_id>.json files in output_dir into one DataFrame.

    If metadata_fn is given, the DataFrame is also written to that CSV file.
    """
    rows = []
    for json_fn in sorted(Path(output_dir).glob("*/*.json")):
        with open(json_fn, encoding="utf-8") as fn:
            video_obj = json.load(fn)
        rows.append(asdict(VideoMetadata.from_json(video_obj)))

    columns = [field.name for field in fields(VideoMetadata)]
    metadata = pd.DataFrame(rows, columns=columns)
    if metadata_fn:
        metadata.to_csv(metadata_fn, index=False)
        logger.info("Saved metadata of %d videos to %s", len(metadata), metadata_fn)
    return metadata


# the function below is based on this one: https://github.com/davidteather/TikTok-Api/blob/main/examples/user_example.py


async def get_video_urls(tt_ent, ent_type="user", video_ct=30, headless=True):
    if ent_type not in ["user", "hashtag", "video_related"]:
        raise Exception(
            'Only allowed `ent_type` values are "user", "hashtag", or "video_related".'
        )

    url_p1 = "https://www.tiktok.com/@"
    url_p2 = "/video/"
    tt_list = []

    async with TikTokApi() as api:
        await api.create_sessions(
            headless=headless,
            ms_tokens=[ms_token],
            num_sessions=1,
            sleep_after=3,
            context_options=context_dict,
        )
        if ent_type == "user":
            ent = api.user(tt_ent)
        elif ent_type == "hashtag":
            ent = api.hashtag(name=tt_ent)
        else:
            ent = api.video(url=tt_ent)

        if ent_type in ["user", "hashtag"]:
            async for video in ent.videos(count=video_ct):
                tt_list.append(video.as_dict)
        else:
            async for related_video in ent.related_videos(count=video_ct):
                tt_list.append(related_video.as_dict)

    id_list = [i["id"] for i in tt_list]
    if ent_type == "user":
        video_list = [url_p1 + tt_ent + url_p2 + i for i in id_list]
    else:
        author_list = [i["author"]["uniqueId"] for i in tt_list]
        video_list = []
        for n, i in enumerate(author_list):
            video_url = url_p1 + author_list[n] + url_p2 + id_list[n]
            video_list.append(video_url)
    return video_list[:video_ct]


def save_tiktok_multi_urls(
    video_urls: str | list[str],
    save_video: bool = False,
    save_metadata: bool = False,
    sleep: int = 4,
    browser_name: str | None = None,
    output_dir: str | os.PathLike = "output",
) -> None:
    if "cookies" not in globals() and browser_name is None:
        raise BrowserNotSpecifiedError
    if type(video_urls) is str:
        tt_urls = open(video_urls).read().splitlines()
    else:
        tt_urls = video_urls
    for u in tt_urls:
        save_tiktok(u, save_video, save_metadata, output_dir, browser_name)
        time.sleep(random.randint(1, sleep))
    logger.info("Saved %d videos and/or metadata files", len(tt_urls))


def save_tiktok_multi_page(
    tt_ent: str,
    ent_type: str = "user",
    video_ct: int = 30,
    headless: bool = True,
    save_video: bool = False,
    save_metadata: bool = False,
    sleep: int = 4,
    browser_name: str | None = None,
    output_dir: str | os.PathLike = "output",
) -> None:
    video_urls = asyncio.run(get_video_urls(tt_ent, ent_type, video_ct, headless))
    save_tiktok_multi_urls(
        video_urls, save_video, save_metadata, sleep, browser_name, output_dir
    )


# the function below is based on this one: https://github.com/davidteather/TikTok-Api/blob/main/examples/comment_example.py


async def get_comments(video_id, comment_count=30, headless=True):
    comment_list = []
    async with TikTokApi() as api:
        await api.create_sessions(
            headless=headless,
            ms_tokens=[ms_token],
            num_sessions=1,
            sleep_after=3,
            context_options=context_dict,
        )
        video = api.video(id=video_id)
        async for comment in video.comments(count=comment_count):
            comment_list.append(comment.as_dict)
    return pd.DataFrame(comment_list)


def save_tiktok_comments(
    video_url,
    filename="",
    comment_count=30,
    headless=True,
    save_comments=True,
    return_comments=True,
):
    video_id = int(re.findall(video_id_regex, video_url)[0])
    comment_results = asyncio.run(get_comments(video_id, comment_count, headless))
    if save_comments:
        if filename == "":
            regex_url = re.findall(url_regex, video_url)[0]
            filename = regex_url.replace("/", "_") + "_comments.csv"
        data_to_save = deduplicate_metadata(filename, comment_results, "cid")
        data_to_save.to_csv(filename, mode="w", index=False)
        logger.info("%d comments saved.", len(comment_results))
    if return_comments:
        return comment_results
