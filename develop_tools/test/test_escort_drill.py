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

    def test_parse_ticket_count_uses_numerator_before_slash(self):
        self.assertEqual(drill._parse_ticket_count('0/6'),0)
        self.assertEqual(drill._parse_ticket_count('1110/6'),0)
        self.assertEqual(drill._parse_ticket_count('12/6'),2)
        self.assertEqual(drill._parse_ticket_count(' 0/6'),0)
        self.assertEqual(drill._parse_ticket_count('2'),2)
        self.assertIsNone(drill._parse_ticket_count('UT'))
        self.assertIsNone(drill._parse_ticket_count(''))

    def test_global_ticket_count_reads_wide_fraction_strip(self):
        device=SimpleNamespace(identifier='Global_en-us',ocr=Mock(),logger=Mock())
        seen=[]
        def ocr_res(dev,area,lang,name):
            seen.append(area)
            return '0/6'
        device.ocr.get_region_res.side_effect=ocr_res
        with patch.object(drill,'_is_escort_stage',return_value=False):
            self.assertEqual(drill.get_drill_ticket(device),0)
        self.assertEqual(seen,[(1040,96,1100,120)])

    def test_global_ticket_count_falls_back_to_shifted_strip(self):
        device=SimpleNamespace(identifier='Global_en-us',ocr=Mock(),logger=Mock())
        seen=[]
        def ocr_res(dev,area,lang,name):
            seen.append(area)
            return 'UT' if area==(1040,96,1100,120) else '2/6'
        device.ocr.get_region_res.side_effect=ocr_res
        with patch.object(drill,'_is_escort_stage',return_value=False):
            self.assertEqual(drill.get_drill_ticket(device),2)
        self.assertEqual(seen,[(1040,96,1100,120),(980,96,1120,120)])

    def test_global_unreadable_ticket_count_stops_instead_of_assuming(self):
        device=SimpleNamespace(identifier='Global_en-us',ocr=Mock(),logger=Mock())
        device.ocr.get_region_res.return_value=[]
        with patch.object(drill,'_is_escort_stage',return_value=False):
            with self.assertRaises(RuntimeError):drill.get_drill_ticket(device)

    def test_open_drill_with_zero_tickets_skips_start_and_sweep(self):
        device=SimpleNamespace(identifier='Global_en-us',server='Global',logger=Mock(),
            config=SimpleNamespace(drill_enable_sweep=True))
        with patch.object(drill,'to_drill'),patch.object(drill,'_is_escort_stage',return_value=False),patch.object(drill,'get_drill_ticket',return_value=0),patch.object(drill,'finish_existing_drill') as finish,patch.object(drill,'fight_one_drill') as fight,patch.object(drill,'sweep_drill') as sweep:
            result=drill.solve_drill(device,('Assault','open'))
        self.assertIsNone(result)
        finish.assert_not_called()
        fight.assert_not_called()
        sweep.assert_not_called()
        self.assertTrue(any('No drill ticket left' in str(c) for c in device.logger.info.call_args_list))

    def test_not_enough_ticket_notice_closes_popup_and_returns_no_ticket(self):
        device=SimpleNamespace(identifier='Global_en-us',server='Global',logger=Mock(),click=Mock())
        with patch.object(drill.picture,'co_detect',return_value='drill_not-enough-ticket'):
            result=drill.start_drill(device)
        self.assertEqual(result,'no_ticket')
        device.click.assert_called_once_with(640,504)

    def test_no_ticket_popup_is_treated_as_clean_skip(self):
        device=SimpleNamespace(identifier='Global_en-us',server='Global',logger=Mock(),
            config=SimpleNamespace(drill_enable_sweep=True))
        with patch.object(drill,'to_drill'),patch.object(drill,'_is_escort_stage',return_value=False),patch.object(drill,'get_drill_ticket',return_value=1),patch.object(drill,'fight_one_drill',return_value='no_ticket'),patch.object(drill,'sweep_drill') as sweep:
            result=drill.solve_drill(device,('Assault','open'))
        self.assertIsNone(result)
        sweep.assert_not_called()

class EscortResumeTests(unittest.TestCase):
    setUp = EscortDrillTests.setUp
    device = EscortDrillTests.device
    def detail(self):
        device=self.device()
        path=os.environ.get('BAAS_ESCORT_DETAIL_SCREENSHOT')
        if not path:self.skipTest('Set BAAS_ESCORT_DETAIL_SCREENSHOT')
        device.latest_img_array=cv2.resize(cv2.imread(path),(1280,720),interpolation=cv2.INTER_AREA)
        device.to_main_page=Mock()
        return device

    def test_detail_is_not_overview(self):
        device=self.detail()
        self.assertFalse(image.compare_image(device,'drill_select-drill-menu-current',.95))

    def test_active_detail_is_fighting_not_no_drill_open(self):
        for scale in [1,1.5,2]:
            device=self.detail()
            device.latest_img_array=cv2.resize(device.latest_img_array,(int(1280*scale),int(720*scale)))
            device.ratio=scale
            self.assertEqual(drill.check_drill_state(device),('Escort','fighting'))

    def test_task_started_on_active_detail_does_not_leave_or_restart(self):
        device=self.detail()
        with patch.object(drill,'solve_drill') as solve,patch.object(drill,'to_joint_firing_menu') as menu:
            self.assertTrue(drill.implement(device))
        device.to_main_page.assert_not_called()
        menu.assert_not_called()
        solve.assert_called_once_with(device,('Escort','fighting'))

    def test_to_drill_is_noop_on_existing_detail(self):
        device=self.detail()
        with patch.object(picture,'co_detect') as detect:
            drill.to_drill(device,'Escort')
        detect.assert_not_called()
        device.click.assert_not_called()

    def test_stale_open_state_resumes_without_start_or_ticket_subtraction(self):
        device=self.detail()
        device.config=SimpleNamespace(drill_enable_sweep=True)
        with patch.object(drill,'to_drill'),patch.object(drill,'get_drill_ticket',return_value=2),patch.object(drill,'finish_existing_drill') as finish,patch.object(drill,'fight_one_drill') as fight,patch.object(drill,'sweep_drill') as sweep:
            drill.solve_drill(device,('Escort','open'))
        finish.assert_called_once_with(device)
        fight.assert_not_called()
        sweep.assert_called_once_with(device,'Escort',2)

    def test_start_is_idempotent_and_does_not_click_forfeit(self):
        device=self.detail()
        with patch.object(picture,'co_detect') as detect:
            drill.start_drill(device)
        detect.assert_not_called()
        device.click.assert_not_called()

    def test_detail_ticket_ocr_reads_numerator_and_not_title(self):
        device=self.detail();device.ocr=Mock()
        device.ocr.get_region_res.return_value=['2']
        self.assertEqual(drill.get_drill_ticket(device),2)
        self.assertEqual(device.ocr.get_region_res.call_args.args[1],(1040,96,1100,120))

    def test_unknown_detail_ticket_ocr_stops_instead_of_guessing(self):
        device=self.detail();device.ocr=Mock()
        device.ocr.get_region_res.return_value=[]
        with self.assertRaises(RuntimeError):drill.get_drill_ticket(device)

    def test_detail_is_valid_end_after_a_battle(self):
        device=self.detail()
        device.update_screenshot_array.side_effect=RuntimeError('detail not recognized')
        with patch.object(picture.color,'wait_loading'),patch.object(picture,'deal_with_pop_ups',return_value=False):
            self.assertEqual(drill.wait_drill_fight_finish(device),'drill_Escort-stage-menu')

    def test_unknown_forfeit_button_cannot_be_treated_as_start(self):
        device=self.detail();device.ocr=Mock()
        device.latest_img_array[636:665,1120:1225]=0
        device.ocr.get_region_res.return_value=['Forfeit']
        with patch.object(picture,'co_detect') as detect:
            self.assertFalse(drill.start_drill(device))
        detect.assert_not_called();device.click.assert_not_called()

    def test_new_exam_requires_positive_start_text(self):
        device=self.detail();device.ocr=Mock()
        device.latest_img_array[636:665,1120:1225]=0
        device.ocr.get_region_res.return_value=['Start','Drill']
        self.assertEqual(drill.check_drill_state(device),('Escort','open'))

    def test_already_paid_exam_can_resume_with_zero_remaining_tickets(self):
        device=self.detail();device.config=SimpleNamespace(drill_enable_sweep=True)
        with patch.object(drill,'to_drill'),patch.object(drill,'get_drill_ticket',return_value=0),patch.object(drill,'finish_existing_drill') as finish,patch.object(drill,'fight_one_drill') as fight,patch.object(drill,'sweep_drill') as sweep:
            drill.solve_drill(device,('Escort','fighting'))
        finish.assert_called_once_with(device)
        fight.assert_not_called();sweep.assert_not_called()

    def test_native_progress_selects_next_unfinished_round(self):
        for completed in [0,1,2]:
            device=self.detail()
            import json
            device.rgb_feature=json.loads((ROOT/'src/rgb_feature/Global_en-us.json').read_text())['rgb_feature']
            for x in [756,790][:completed]:
                device.latest_img_array[672,x]=(100,230,180)
            with patch.object(drill,'fight_one_drill',return_value=True) as fight:
                self.assertTrue(drill.finish_existing_drill(device))
            fight.assert_called_once_with(device,False,completed+1)

    def test_unknown_progress_does_not_reuse_round_one(self):
        device=self.detail()
        import json
        device.rgb_feature=json.loads((ROOT/'src/rgb_feature/Global_en-us.json').read_text())['rgb_feature']
        device.latest_img_array[672,756]=0
        with patch.object(drill,'fight_one_drill') as fight:
            self.assertFalse(drill.finish_existing_drill(device))
        fight.assert_not_called()

    def test_actual_ready_screen_accepts_drill_start_label(self):
        path=os.environ.get('BAAS_ESCORT_READY_SCREENSHOT')
        if not path:self.skipTest('Set BAAS_ESCORT_READY_SCREENSHOT')
        for tokens in [['Drill Start'],['Drill','Start']]:
            device=self.device()
            device.latest_img_array=cv2.resize(cv2.imread(path),(1280,720),interpolation=cv2.INTER_AREA)
            device.ocr=Mock();device.ocr.get_region_res.return_value=tokens
            self.assertFalse(image.compare_image(device,'drill_Escort-forfeit'))
            self.assertEqual(drill.check_drill_state(device),('Escort','open'))
            device.click.assert_not_called()



class EscortSweepPopupTests(unittest.TestCase):
    setUp = EscortDrillTests.setUp

    def popup(self):
        path=os.environ.get('BAAS_ESCORT_SWEEP_SCREENSHOT')
        if not path:self.skipTest('Set BAAS_ESCORT_SWEEP_SCREENSHOT')
        frame=cv2.imread(path)
        self.assertIsNotNone(frame)
        return SimpleNamespace(identifier='Global_en-us',server='Global',ratio=1,
            latest_img_array=cv2.resize(frame,(1280,720),interpolation=cv2.INTER_AREA),
            logger=Mock(),click=Mock(),flag_run=True,is_android_device=False,
            rgb_feature={},screenshot_interval=0,update_screenshot_array=Mock())

    def test_current_sweep_popup_is_recognized_at_multiple_scales(self):
        for scale in [1,1.5,2]:
            device=self.popup()
            device.latest_img_array=cv2.resize(device.latest_img_array,(int(1280*scale),int(720*scale)))
            device.ratio=scale
            device.update_screenshot_array.side_effect=RuntimeError('popup not recognized')
            with patch.object(picture.color,'wait_loading'),patch.object(picture.color,'match_rgb_feature',return_value=False),patch.object(picture,'deal_with_pop_ups',return_value=False):
                result=picture.co_detect(device,img_ends=['drill_sweep-menu','drill_sweep-menu2'],skip_first_screenshot=True)
            self.assertIn(result,['drill_sweep-menu','drill_sweep-menu2'])
            device.click.assert_not_called()

    def test_new_popup_template_does_not_match_stage_screen(self):
        path=os.environ.get('BAAS_ESCORT_READY_SCREENSHOT')
        if not path:self.skipTest('Set BAAS_ESCORT_READY_SCREENSHOT')
        device=self.popup()
        device.latest_img_array=cv2.resize(cv2.imread(path),(1280,720),interpolation=cv2.INTER_AREA)
        self.assertFalse(image.compare_image(device,'drill_sweep-menu2'))

    def test_sweep_flow_routes_current_popup_to_start_sweep(self):
        device=self.popup()
        calls=[]
        def detect(dev,rgb_ends,rgb_reactions,img_ends,img_reactions,skip):
            calls.append((img_ends,img_reactions))
            if len(calls)==1:
                matches=[key for key in img_ends if image.compare_image(dev,key)]
                self.assertTrue(matches,'Sweep popup must end the opening stage')
                return matches[0]
            self.assertEqual(img_ends,'drill_sweep-complete')
            key=calls[0][0][1]
            self.assertTrue(image.compare_image(dev,key))
            x,y=img_reactions[key]
            self.assertTrue(737<x<1055 and 430<y<500,'Start Sweep click must hit yellow button')
            dev.click(x,y)
            return img_ends
        with patch.object(drill,'to_drill'),patch.object(picture,'co_detect',side_effect=detect):
            drill.sweep_drill(device,'Escort',1)
        self.assertEqual(len(calls),2)
        device.click.assert_any_call(880,462)

if __name__=='__main__':unittest.main()
