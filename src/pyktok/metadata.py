from dataclasses import dataclass
from datetime import datetime


@dataclass
class VideoMetadata:
    """One row of video metadata, built from TikTok's raw JSON for a single video.

    The fields (and their order) match the columns of old `generate_data_row`.
    """

    video_id: str
    video_timestamp: str = ""
    video_duration: int | None = None
    video_locationcreated: str = ""
    video_diggcount: int | None = None
    video_sharecount: int | None = None
    video_commentcount: int | None = None
    video_playcount: int | None = None
    video_description: str = ""
    video_is_ad: bool = False
    video_stickers: str = ""
    author_username: str = ""
    author_name: str = ""
    author_followercount: int | None = None
    author_followingcount: int | None = None
    author_heartcount: int | None = None
    author_videocount: int | None = None
    author_diggcount: int | None = None
    author_verified: bool = False
    poi_name: str = ""
    poi_address: str = ""
    poi_city: str = ""

    @classmethod
    def from_json(cls, video_obj: dict) -> "VideoMetadata":
        video = video_obj.get("video", {})
        stats = video_obj.get("stats", {})
        author_stats = video_obj.get("authorStats", {})
        poi = video_obj.get("poi", {})

        # depending on the page format, "author" is either the username or a dict
        author = video_obj.get("author", {})
        if isinstance(author, str):
            author_username = author
            author = {}
        else:
            author_username = author.get("uniqueId", "")

        timestamp = ""
        if video_obj.get("createTime"):
            timestamp = datetime.fromtimestamp(int(video_obj["createTime"])).isoformat()

        stickers = []
        for sticker in video_obj.get("stickersOnItem", []):
            stickers.extend(sticker.get("stickerText", []))

        return cls(
            video_id=video_obj["id"],
            video_timestamp=timestamp,
            video_duration=video.get("duration"),
            video_locationcreated=video_obj.get("locationCreated", ""),
            video_diggcount=stats.get("diggCount"),
            video_sharecount=stats.get("shareCount"),
            video_commentcount=stats.get("commentCount"),
            video_playcount=stats.get("playCount"),
            video_description=video_obj.get("desc", ""),
            video_is_ad=video_obj.get("isAd", False),
            video_stickers=";".join(stickers),
            author_username=author_username,
            author_name=author.get("nickname", video_obj.get("nickname", "")),
            author_followercount=author_stats.get("followerCount"),
            author_followingcount=author_stats.get("followingCount"),
            author_heartcount=author_stats.get("heartCount"),
            author_videocount=author_stats.get("videoCount"),
            author_diggcount=author_stats.get("diggCount"),
            author_verified=author.get("verified", False),
            poi_name=poi.get("name", ""),
            poi_address=poi.get("address", ""),
            poi_city=poi.get("city", ""),
        )
