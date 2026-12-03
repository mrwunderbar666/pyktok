import pandas as pd

from pyktok import pyktok


class FakeClient:
    """Stands in for UnofficialApiClient: yields 50 top-level comments."""

    def __init__(self, browser):
        self.browser = browser

    def get_comments(self, video_id, replies=True):
        assert replies is False  # TikTokApi did not return replies either
        for i in range(50):
            yield {"cid": str(i), "aweme_id": str(video_id), "text": f"comment {i}"}


def test_save_tiktok_comments(monkeypatch, tmp_path):
    monkeypatch.setattr(pyktok, "UnofficialApiClient", FakeClient)
    monkeypatch.chdir(tmp_path)
    url = "https://www.tiktok.com/@tiktok/video/7106594312292453675"

    comments = pyktok.save_tiktok_comments(url, comment_count=30)

    assert len(comments) == 30
    assert comments["aweme_id"].unique().tolist() == ["7106594312292453675"]
    saved = pd.read_csv(tmp_path / "@tiktok_video_7106594312292453675_comments.csv")
    assert saved["cid"].tolist() == list(range(30))

    # saving again with more comments appends only the new ones
    pyktok.save_tiktok_comments(url, comment_count=40, return_comments=False)
    saved = pd.read_csv(tmp_path / "@tiktok_video_7106594312292453675_comments.csv")
    assert len(saved) == 40
