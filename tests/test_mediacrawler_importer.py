from pathlib import Path

from app.models.voc import Platform
from app.services.mediacrawler_importer import MediaCrawlerImporter


def test_mediacrawler_importer_normalizes_all_platforms():
    importer = MediaCrawlerImporter(Path("MediaCrawler/data"))
    posts = importer.load_posts()

    assert {post.platform for post in posts} >= {
        Platform.xiaohongshu,
        Platform.bilibili,
        Platform.douyin,
        Platform.weibo,
    }
    assert all(post.keyword == "小鹏汽车" for post in posts)
    assert all(post.metrics.hot_score > 0 for post in posts)


def test_mediacrawler_importer_links_comments_to_posts():
    importer = MediaCrawlerImporter(Path("MediaCrawler/data"))
    posts = importer.load_posts()

    posts_with_comments = [post for post in posts if post.comments]
    assert posts_with_comments
    for post in posts_with_comments:
        assert post.comments == sorted(post.comments, key=lambda comment: comment.likes, reverse=True)
        assert all(comment.text for comment in post.comments)


def test_mediacrawler_importer_filters_platform():
    importer = MediaCrawlerImporter(Path("MediaCrawler/data"))
    batch = importer.hotboard_batch(limit=10, platform=Platform.douyin)

    assert batch.posts
    assert {post.platform for post in batch.posts} == {Platform.douyin}


def test_mediacrawler_parse_count_supports_chinese_units():
    importer = MediaCrawlerImporter(Path("MediaCrawler/data"))

    assert importer._parse_count("1.1万") == 11000
    assert importer._parse_count("2w") == 20000
    assert importer._parse_count("1,234") == 1234
    assert importer._parse_count(99) == 99


def test_mediacrawler_comment_relevance_filters_topic_drift():
    importer = MediaCrawlerImporter(Path("MediaCrawler/data"))

    assert importer._is_relevant_comment("小鹏P7雨天真的很滑", post_is_explicit_xpeng=True)
    assert importer._is_relevant_comment("这车续航和充电体验一般", post_is_explicit_xpeng=True)
    assert not importer._is_relevant_comment("这个视频拍得真好，摄影很厉害", post_is_explicit_xpeng=True)
    assert not importer._is_relevant_comment("特斯拉内饰有害物质也挺狠", post_is_explicit_xpeng=True)
