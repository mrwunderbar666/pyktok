import datetime
import logging
import random
import time
from typing import Literal

import browser_cookie3
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

logger = logging.getLogger(__name__)


class UnofficialApiClient:
    """Adaptation of traktok's hidden API (see https://github.com/JBGruber/traktok/)"""

    _max_retries = 5
    _sleep_pool = range(1, 6)

    def __init__(self, browser: Literal["chrome", "firefox"]):
        self._session = requests.sessions.Session()
        retries = Retry(
            total=self._max_retries,
            backoff_factor=1,  # waits 0.5s, 1s, 2s, 4s, ...
            status_forcelist=list(range(500, 600)),
            allowed_methods=None,  # retry all methods, including POST
        )
        self._session.mount("http://", HTTPAdapter(max_retries=retries))
        self._session.mount("https://", HTTPAdapter(max_retries=retries))

        if browser == "chrome":
            self._cookies = browser_cookie3.chrome(domain_name="tiktok.com")
        elif browser == "firefox":
            self._cookies = browser_cookie3.firefox(domain_name="tiktok.com")

    def get_comment_page(self, video_id, cursor=0, comment_id=None):
        """One page (up to 20) of comments of a video, or of replies to comment_id."""
        if comment_id is None:
            url = "https://www.tiktok.com/api/comment/list/"
            params = {"aweme_id": video_id}
        else:
            url = "https://www.tiktok.com/api/comment/list/reply/"
            params = {"item_id": video_id, "comment_id": comment_id}
        # requests without aid fail
        params.update(aid=1988, count=20, cursor=cursor)
        r = self._session.get(url, params=params, cookies=self._cookies)
        return r.json()

    def get_comments(
        self,
        video_id,
        cursor=0,
        comment_id=None,
        replies=True,
    ):
        """Yields raw comments (and replies, after the comment they belong to)."""
        res = self.get_comment_page(video_id, cursor, comment_id=comment_id)
        if res is None or res.get("status_code") != 0:
            return
        for comment in res.get("comments") or []:
            yield comment
            if (
                replies
                and comment_id is None
                and comment.get("reply_comment_total", 0) > 0
            ):
                time.sleep(random.random() * random.choice(self._sleep_pool))
                yield from self.get_comments(
                    video_id,
                    0,
                    comment_id=comment["cid"],
                    replies=replies,
                )
        if res.get("has_more") == 1:
            time.sleep(random.random() * random.choice(self._sleep_pool))
            yield from self.get_comments(
                video_id, res["cursor"], comment_id=comment_id, replies=replies
            )
