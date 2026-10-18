"""Close-button detection and coordinate override for Global startup news.

Positions use BAAS's 1280x720 reference space; Baas_thread.click applies
screen scaling. Prefer the overlay's own X to its obscured background icons.
"""
import os
import re


ENV_NAME = 'BAAS_GLOBAL_NEWS_CLOSE_POSITION'


def global_news_close_position(default=(1239, 50)):
    value = os.environ.get(ENV_NAME)
    if value is None:
        return default
    match = re.fullmatch(r'\s*(\d+)\s*,\s*(\d+)\s*', value)
    if match:
        x, y = map(int, match.groups())
        if 0 <= x < 1280 and 0 <= y < 720:
            return x, y
    raise ValueError(f'{ENV_NAME} must be x,y within the 1280x720 reference screen')


def find_global_news_close(baas):
    """Locate the announcement's X in reference coordinates, not its backdrop.

    Restrict search to the top-right corner and use a high-confidence template.
    The caller must limit this to contexts already handling startup news.
    """
    if baas.server != "Global":
        return None
    from core import image, position
    template = position.image_dic.get(baas.identifier, {}).get("main_page_news-close")
    if template is None:
        return None
    point = image.search_in_area(baas, "main_page_news-close", (1120, 0, 1280, 100),
                                 threshold=0.92, rgb_diff=20)
    if point is False:
        return None
    height, width = template.shape[:2]
    center = (point[0] + width // 2, point[1] + height // 2)
    return global_news_close_position(center)
