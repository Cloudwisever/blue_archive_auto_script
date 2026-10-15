"""Run with: python -m unittest develop_tools.test.test_startup_news_position"""
import ast
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from core.startup_notice import global_news_close_position

ROOT = Path(__file__).resolve().parents[2]


class StartupNewsPositionTests(unittest.TestCase):
    def test_default_preserves_current_global_coordinate(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(global_news_close_position(), (1239, 50))

    def test_unconfigured_global_fallback_preserves_existing_position(self):
        with patch.dict(os.environ, {}, clear=True):
            args, kwargs = self.main_page_arguments('Global')
        self.assertEqual(args[4]['main_page_news'], (1239, 50))
        self.assertEqual((kwargs['tentative_x'], kwargs['tentative_y']), (1238, 45))

    def test_custom_coordinate_is_in_reference_pixels(self):
        with patch.dict(os.environ, {'BAAS_GLOBAL_NEWS_CLOSE_POSITION': ' 1200, 80 '}):
            self.assertEqual(global_news_close_position(), (1200, 80))

    def test_bad_coordinate_is_rejected(self):
        for value in ['-1,50', '1280,50', '100,720', '1.5,50', '50', 'x,y', '']:
            with self.subTest(value=value), patch.dict(os.environ, {'BAAS_GLOBAL_NEWS_CLOSE_POSITION': value}):
                with self.assertRaisesRegex(ValueError, 'BAAS_GLOBAL_NEWS_CLOSE_POSITION'):
                    global_news_close_position()

    def main_page_arguments(self, server):
        tree = ast.parse((ROOT / 'core/Baas_thread.py').read_text(encoding='utf-8'))
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'Baas_thread')
        method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == 'to_main_page')
        captured = []
        namespace = {'global_news_close_position': global_news_close_position,
                     'picture': SimpleNamespace(co_detect=lambda *args, **kwargs: captured.append((args, kwargs)))}
        exec(compile(ast.Module(body=[method], type_ignores=[]), '<native to_main_page>', 'exec'), namespace)
        namespace['to_main_page'](SimpleNamespace(server=server))
        return captured[0]

    def test_recognized_and_fallback_global_click_use_same_custom_point(self):
        with patch.dict(os.environ, {'BAAS_GLOBAL_NEWS_CLOSE_POSITION': '1200,80'}):
            args, kwargs = self.main_page_arguments('Global')
        self.assertEqual(args[4]['main_page_news'], (1200, 80))
        self.assertEqual((kwargs['tentative_x'], kwargs['tentative_y']), (1200, 80))

    def test_other_servers_keep_their_existing_clicks(self):
        with patch.dict(os.environ, {'BAAS_GLOBAL_NEWS_CLOSE_POSITION': '1200,80'}):
            for server in ['CN', 'JP']:
                args, kwargs = self.main_page_arguments(server)
                self.assertEqual(args[4]['main_page_news'], (1142, 104))
                self.assertEqual((kwargs['tentative_x'], kwargs['tentative_y']), (1238, 45))

    def test_one_time_popup_table_also_uses_the_override(self):
        tree = ast.parse((ROOT / 'core/picture.py').read_text(encoding='utf-8'))
        node = next(node for node in tree.body if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == 'GAME_ONE_TIME_POP_UPS' for target in node.targets))
        namespace = {'global_news_close_position': global_news_close_position}
        with patch.dict(os.environ, {'BAAS_GLOBAL_NEWS_CLOSE_POSITION': '1200,80'}):
            exec(compile(ast.Module(body=[node], type_ignores=[]), '<native popup table>', 'exec'), namespace)
        self.assertEqual(namespace['GAME_ONE_TIME_POP_UPS']['Global']['main_page_news'], (1200, 80))
        self.assertEqual(namespace['GAME_ONE_TIME_POP_UPS']['CN']['main_page_news'], (1142, 104))


if __name__ == '__main__':
    unittest.main()
