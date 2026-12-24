import re

from core import picture, image
from core.color import match_rgb_feature
from core.image import compare_rgb
from module.main_story import auto_fight


_TICKET_FRACTION = re.compile(r'(\d)\s*/\s*\d')


def _parse_ticket_count(value):
    if value is None:
        return None
    if not isinstance(value, str):
        if not value:
            return None
        value = value[0]
    text = str(value).strip()
    match = _TICKET_FRACTION.search(text)
    if match:
        return int(match.group(1))
    if len(text) == 1 and text in ('0', '1', '2', '3', '4', '5', '6'):
        return int(text)
    return None


def _is_escort_stage(self):
    return (getattr(self, "identifier", None) == "Global_en-us"
            and getattr(self, "latest_img_array", None) is not None
            and image.compare_image(self, "drill_Escort-stage-menu"))


def _escort_detail_state(self):
    if not _is_escort_stage(self):
        return None
    if image.compare_image(self, "drill_Escort-forfeit"):
        return "fighting"
    # Never treat an unrecognized bottom-right button as Start: it may be
    # Forfeit. Require positive text recognition for a new exam.
    ocr = getattr(self, "ocr", None)
    if ocr is not None:
        text = ocr.get_region_res(self, (1080, 636, 1240, 672), "en-us", "Drill Start Button")
        label = "".join(c for c in " ".join(text or []).lower() if c.isalnum())
        if label in ("start", "startdrill", "drillstart", "startexam"):
            return "open"
    return None


def implement(self):
    if self.server == "JP":
        return True
    if getattr(self, "identifier", None) == "Global_en-us":
        self.update_screenshot_array()
        if _is_escort_stage(self):
            state = check_drill_state(self)
            if not state:
                self.logger.warning("Escort detail state unknown; stop without starting or forfeiting")
                return False
            return solve_drill(self, state) is not False
    self.to_main_page()
    to_joint_firing_menu(self)
    state = check_drill_state(self)
    if not state:
        self.logger.info("No drill open.")
        return True
    return solve_drill(self, state) is not False


def to_joint_firing_menu(self):
    drill_position = {
        "CN": (1002, 439),
        "Global": (1002, 439),
        "JP": (1002, 439)
    }
    rgb_possibles = {
        "main_page": picture.MAIN_PAGE_BUS_BUTTON[self.server],
        "reward_acquired": (640, 100)
    }
    img_ends = [("drill_select-drill-menu", 0.95)]
    if self.server == "Global":
        img_ends.extend([("drill_select-drill-menu-current", 0.95), "drill_Escort-stage-menu"])
    img_possibles = {
        "main_page_bus": drill_position[self.server],
        "drill_Season-Record": (119, 101),
        "drill_drill-finish": (644, 525),
    }
    img_possibles.update(picture.GAME_ONE_TIME_POP_UPS[self.server])
    picture.co_detect(self, None, rgb_possibles, img_ends, img_possibles, True)


def check_drill_state(self):
    self.logger.info("Get Drill State.")
    if _is_escort_stage(self):
        current = _escort_detail_state(self)
        if current:
            self.logger.info("Escort detail state: " + current)
            return ("Escort", current)
        self.logger.warning("Cannot identify Escort Start/Forfeit button")
        return False
    state = ["fighting", "open", "lock", "next"]
    open_state = False
    state_checked = [
        ["Assault", False],
        ["Defense", False],
        ["Shooting", False]
    ]
    if self.server == "Global":
        state_checked.append(["Escort", False])

    for i in range(0, 3):  # try 3 time as picture loading need time
        if i >= 1:
            self.logger.info("Retry : " + str(i) + ".")
            self.update_screenshot_array()
        for t in state_checked:
            if t[1]:
                continue
            # The yellow open banner alone does not identify the drill type.
            if t[0] == "Escort" and not image.compare_image(self, "drill_Escort-name"):
                continue
            for s in state:
                img_name = "drill_" + t[0] + "-" + s
                if image.compare_image(self, img_name):
                    t[1] = True
                    if s == "open" or s == "fighting":
                        open_state = (t[0], s)
                    self.logger.info(t[0] + "   \t: " + s)
                    break
            if not t[1]:
                self.logger.info(t[0] + "   \t: unknown.")
        for t in state_checked:
            if not t[1] and open_state:
                return open_state
            elif not t[1] and not open_state:
                break
        else:
            break
    return open_state


def solve_drill(self, state):
    drill_name = state[0]
    drill_state = state[1]
    to_drill(self, drill_name)
    if _is_escort_stage(self):
        drill_state = _escort_detail_state(self)
        if drill_state is None:
            self.logger.warning("Escort detail state unknown; stop without consuming a ticket")
            return False
    drill_ticket = get_drill_ticket(self)

    if drill_state == "fighting":
        if finish_existing_drill(self) is False:
            return False
        if self.config.drill_enable_sweep and drill_ticket > 0:
            self.logger.info("Sweep drill.")
            sweep_drill(self, drill_name, drill_ticket)
            return
    if drill_state == "open" and drill_ticket == 0:
        self.logger.info("No drill ticket left.")
        return
    if drill_state == "open" and drill_ticket > 0:
        drill_ticket -= 1
        result = fight_one_drill(self, True)
        if result == "no_ticket":
            return
        if result is False:
            return False
    if self.config.drill_enable_sweep and drill_ticket > 0:
        self.logger.info("Sweep drill.")
        sweep_drill(self, drill_name, drill_ticket)


def get_drill_fighting_state(self):
    img_ends = ["drill_give-up-drill", "drill_start-drill"]
    return picture.co_detect(self, None, None, img_ends, None, True)


def to_drill(self, drill_name):
    if drill_name == "Escort" and _is_escort_stage(self):
        return
    position = {
        "CN": {
            "Assault": (166, 440),
            "Defense": (716, 396),
            "Shooting": (1113, 343),
        },
        "Global": {
            "Assault": (166, 440),
            "Defense": (716, 396),
            "Shooting": (1113, 343),
            "Escort": (716, 396),
        },
        "JP": {
            "Assault": (182, 363),
            "Defense": (716, 396),
            "Shooting": (1113, 343),
        }
    }

    img_ends = [
        "drill_Escort-stage-menu",
        "drill_Season-Record",
    ]
    img_possibles = {
        "drill_select-drill-menu": position[self.server][drill_name],
        'normal_task_fight-confirm': (1168, 659),
        "drill_drill-finish": (644, 525)
    }
    if self.server == "Global":
        img_possibles["drill_select-drill-menu-current"] = position[self.server][drill_name]
    picture.co_detect(self, None, None, img_ends, img_possibles, True)


def get_drill_ticket(self):
    region = {
        "CN": (938, 95, 975, 117),
        "Global_en-us": (938, 95, 975, 117),
        "Global_zh-tw": (938, 95, 975, 117),
        "Global_ko-kr": (928, 95, 975, 117),
        "JP": (938, 95, 975, 117),
    }
    escort = _is_escort_stage(self)
    if self.identifier == "Global_en-us":
        # The drill name and ticket widget share one header row, so the
        # numerator x-position shifts with the drill name. Read a wide strip
        # and parse the digit immediately before "/" instead of trusting a
        # fixed single-digit box that can overlap the title text.
        areas = [(1040, 96, 1100, 120), (980, 96, 1120, 120)]
        if escort:
            areas.append((995, 94, 1010, 119))
        areas.append(region[self.identifier])
    elif escort:
        areas = [(995, 94, 1010, 119), region[self.identifier]]
    else:
        areas = [region[self.identifier]]
    for area in areas:
        text = self.ocr.get_region_res(self, area, 'en-us', "Drill Ticket Count")
        count = _parse_ticket_count(text)
        if count is not None:
            return count
    if escort or self.identifier == "Global_en-us":
        raise RuntimeError("Drill ticket count unreadable; stop instead of guessing")
    self.logger.info("Drill Ticket Num Unknown. Assume Enough.")
    return 3


def fight_one_drill(self, start=False, last=1):
    if start:
        started = start_drill(self)
        if started == "no_ticket":
            return "no_ticket"
        if started is False:
            return False
        last = 1
    difficulty = self.config.drill_difficulty_list
    formation_num = self.config.drill_fight_formation_list
    for i in range(last-1, 3):
        diff = difficulty[i]
        form_id = formation_num[i]
        self.logger.info("Fight drill [ " + str(difficulty[i]) + " ] with formation [ " + str(formation_num[i]) + " ].")
        to_drill_information(self, diff)
        select_formation(self, form_id)
        # TODO:: borrow character
        enter_fight(self, form_id)
        auto_fight(self, True)
        if wait_drill_fight_finish(self) == "drill_drill-finish":
            self.logger.info("Drill finish.")
            to_joint_firing_menu(self)
            return True


def to_drill_information(self, difficulty):
    difficulty_y = [0, 190, 290, 390, 490]
    img_ends = "drill_drill-information"
    img_possibles = {
        "drill_Season-Record": (1190, difficulty_y[difficulty]),
        "drill_Escort-stage-menu": (1190, difficulty_y[difficulty]),
    }
    picture.co_detect(self, None, None, img_ends, img_possibles, True)


def start_drill(self):
    if _is_escort_stage(self):
        current = _escort_detail_state(self)
        if current == "fighting":
            self.logger.info("Drill already started; keep existing progress")
            return True
        if current != "open":
            self.logger.warning("Start button not confirmed; do not click")
            return False
    self.logger.info("Start Drill.")
    img_possibles = {
        "drill_Season-Record": (1148, 647),
        "drill_Escort-stage-menu": (1148, 647),
    }
    img_ends = ["drill_start-drill-notice"]
    if self.identifier == "Global_en-us":
        img_ends.append("drill_not-enough-ticket")
    result = picture.co_detect(self, None, None, img_ends, img_possibles, True)
    if result == "drill_not-enough-ticket":
        self.click(640, 504)
        self.logger.info("No drill ticket left.")
        return "no_ticket"
    img_ends = ["drill_Season-Record", "drill_Escort-stage-menu"]
    img_possibles = {
        "drill_start-drill-notice": (765, 503),
    }
    picture.co_detect(self, None, None, img_ends, img_possibles, True)


def select_formation(self, i):
    loy = [195, 275, 354, 423]
    y = loy[i - 1]
    rgb_ends = "formation_edit" + str(i)
    rgb_possibles = {
        "formation_edit1": (74, y),
        "formation_edit2": (74, y),
        "formation_edit3": (74, y),
        "formation_edit4": (74, y),
    }
    rgb_possibles.pop("formation_edit" + str(i))
    img_possibles = {"drill_drill-information": (627, 507)}
    picture.co_detect(self, rgb_ends, rgb_possibles, None, img_possibles, True)


def enter_fight(self, i):
    rgb_possibles = {
        "formation_edit" + str(i): (1160, 659),

    }
    rgb_ends = "fighting_feature"
    picture.co_detect(self, rgb_ends, rgb_possibles, None, None, True)


def finish_existing_drill(self):
    self.logger.info("Finish existing drill.")
    last = 1
    while last <= 2:
        if match_rgb_feature(self,  "drill_fight_" + str(last) + "_unfinished"):
            self.logger.info("Drill [ " + str(last) + " ] unfinished. Continue fighting.")
            break
        if match_rgb_feature(self, "drill_fight_" + str(last) + "_finished"):
            last += 1
            self.logger.info("Drill fight [ " + str(last) + " ] finished.")
            continue
        else:
            if _is_escort_stage(self):
                self.logger.warning("Escort progress unreadable; stop instead of reusing a finished formation")
                return False
            self.logger.info("Unknown drill fight [ " + str(last) + " ] state. Assume not finished.")
            break
    return fight_one_drill(self, False, last)


def wait_drill_fight_finish(self):
    img_ends = [
        "drill_Escort-stage-menu",
        "drill_Season-Record",
        "drill_drill-finish",
    ]
    img_possibles = {
        'normal_task_fight-confirm': (1168, 659),
    }
    return picture.co_detect(self, None, None, img_ends, img_possibles, True)


def sweep_drill(self, drill_name, count):
    self.logger.info("Sweep drill [ " + str(count) + " ] times.")
    to_drill(self, drill_name)
    img_ends = [
        "drill_sweep-menu",
        "drill_sweep-menu2",
    ]
    img_possibles = {
        "drill_Season-Record": (818, 654),
    }
    picture.co_detect(self, None, None, img_ends, img_possibles, True)

    self.click(993, 361, count=count-1, wait_over=True)

    img_ends = "drill_sweep-complete"
    img_possibles = {
        "drill_sweep-menu": (880, 462),
        "drill_sweep-menu2": (880, 462),
        "drill_start-sweep-notice": (766, 502),
    }
    picture.co_detect(self, None, None, img_ends, img_possibles, True)
