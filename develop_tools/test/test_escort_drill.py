"""Global Escort drill selection regressions; no emulator interaction."""
import os
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
import cv2
import module
from core import image,picture,position
from module import joint_firing_drill as drill

ROOT=Path(__file__).resolve().parents[2]

class EscortDrillTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr,position,'image_dic',position.image_dic)
        self.addCleanup(setattr,position,'image_x_y_range',position.image_x_y_range)
        data=runpy.run_path(str(ROOT/'src/images/Global_en-us/x_y_range/joint_firing_drill.py'))
        position.image_x_y_range={'Global_en-us':{'drill':data['x_y_range']}}
        position.image_dic={'Global_en-us':{}}
        for key in data['x_y_range']:
            p=ROOT/'src/images/Global_en-us/joint_firing_drill'/(key+'.png')
            if p.exists():position.image_dic['Global_en-us']['drill_'+key]=cv2.imread(str(p))

    def device(self):
        path=os.environ.get('BAAS_ESCORT_SCREENSHOT')
        if not path:self.skipTest('Set BAAS_ESCORT_SCREENSHOT to selection screenshot')
        frame=cv2.imread(path)
        self.assertIsNotNone(frame)
        frame=cv2.resize(frame,(1280,720),interpolation=cv2.INTER_AREA)
        return SimpleNamespace(identifier='Global_en-us',server='Global',ratio=1,
            latest_img_array=frame,logger=Mock(),click=Mock(),flag_run=True,
            is_android_device=False,rgb_feature={},screenshot_interval=0,update_screenshot_array=Mock())

    def test_native_navigation_recognizes_menu_without_click_or_retry(self):
        for ratio in [1,1.5,2]:
            device=self.device()
            device.latest_img_array=cv2.resize(device.latest_img_array,(int(1280*ratio),int(720*ratio)))
            device.ratio=ratio
            device.update_screenshot_array.side_effect=RuntimeError('menu was not recognized')
            with patch.object(picture.color,'wait_loading'),patch.object(picture.color,'match_rgb_feature',return_value=False),patch.object(picture,'deal_with_pop_ups',return_value=False):
                drill.to_joint_firing_menu(device)
            device.click.assert_not_called()
            device.update_screenshot_array.assert_not_called()

    def test_recognizes_escort_open_at_multiple_resolutions(self):
        for ratio in [1,1.5,2]:
            device=self.device()
            device.latest_img_array=cv2.resize(device.latest_img_array,(int(1280*ratio),int(720*ratio)))
            device.ratio=ratio
            self.assertEqual(drill.check_drill_state(device),('Escort','open'))

    def test_generic_open_banner_cannot_claim_escort_without_escort_name(self):
        device=self.device()
        device.latest_img_array[325:360,650:800]=0
        self.assertFalse(drill.check_drill_state(device))

    def test_escort_routes_to_middle_card_with_current_menu_alias(self):
        device=SimpleNamespace(server='Global')
        with patch.object(picture,'co_detect') as detect:
            drill.to_drill(device,'Escort')
        reactions=detect.call_args.args[4]
        self.assertEqual(reactions['drill_select-drill-menu-current'],(716,396))
        self.assertEqual(reactions['drill_select-drill-menu'],(716,396))

    def test_existing_assault_state_still_works(self):
        device=SimpleNamespace(server='Global',logger=Mock(),update_screenshot_array=Mock())
        with patch.object(image,'compare_image',side_effect=lambda _,key:key=='drill_Assault-open'):
            self.assertEqual(drill.check_drill_state(device),('Assault','open'))

    def test_six_available_tickets_are_not_replaced_by_default_three(self):
        device=SimpleNamespace(identifier='Global_en-us',ocr=Mock(),logger=Mock())
        device.ocr.get_region_res.return_value=['6']
        self.assertEqual(drill.get_drill_ticket(device),6)

if __name__=='__main__':unittest.main()
