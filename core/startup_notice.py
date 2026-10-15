"""Coordinate override for Global startup announcements.

Positions use BAAS's 1280x720 reference space; Baas_thread.click applies
screen scaling. This is an opt-in workaround for changed announcement layouts.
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
