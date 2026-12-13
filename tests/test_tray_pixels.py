import unittest
from controller import State
from tray_pixels import tooltip, render_pixels, full_charge, animation_needed, refresh_needed

class TrayTests(unittest.TestCase):
    def test_percentage_only(self):
        self.assertEqual(tooltip(State(battery=87.843,status='Charging | Dock connected')),'Remaining Battery: 88%')
    def test_unavailable_empty(self):
        self.assertEqual(tooltip(State()),'')
    def test_full_percentage(self):
        self.assertEqual(tooltip(State(battery=100)),'Remaining Battery: 100%')
    def test_static_frames(self):
        for style in ('mouse','battery'):
            s=State(battery=50,charging=False)
            self.assertEqual(len(render_pixels(s,style,0)),4096)
            self.assertEqual(render_pixels(s,style,0),render_pixels(s,style,1))
    def test_charging_frames(self):
        for style in ('mouse','battery'):
            s=State(battery=50,charging=True,rgb=(0,255,0))
            self.assertNotEqual(render_pixels(s,style,.2),render_pixels(s,style,1.2))
    def test_disconnected_frames(self):
        for style in ('mouse','battery'):
            self.assertEqual(render_pixels(State(),style,0),render_pixels(State(),style,1))

    def test_full_docked_static_check(self):
        for style in ('mouse','battery'):
            s=State(battery=100,charging=True,rgb=(0,255,0))
            self.assertEqual(render_pixels(s,style,0),render_pixels(s,style,1))
            self.assertNotEqual(render_pixels(s,style,0),render_pixels(State(battery=100,charging=False,rgb=s.rgb),style,0))
    def test_below_full_animates(self):
        for style in ('mouse','battery'):
            s=State(battery=252*100/255,charging=True,rgb=(0,255,0))
            self.assertNotEqual(render_pixels(s,style,.2),render_pixels(s,style,1.2))
    def test_full_check_contrast(self):
        for style,x,y in (('mouse',11,19),('battery',10,15)):
            offset=(y*32+x)*4
            for rgb in ((255,255,255),(0,0,0)):
                expected = bytes((0,0,0,255))
                s=State(battery=100,charging=True,rgb=rgb)
                self.assertEqual(render_pixels(s,style,0)[offset:offset+4],expected)

    def test_charging_green_is_tray_only(self):
        def pixels(frame):
            return {frame[i:i+4] for i in range(0, len(frame), 4)}
        green = bytes((0,255,0,255))
        yellow = bytes((0,255,255,255))  # BGRA
        for style in ('mouse','battery','percentage'):
            for level in (5,45,100):
                state = State(level, True, rgb=(255,255,0))
                frame = render_pixels(state,style,1)
                self.assertIn(green, pixels(frame))
                self.assertNotIn(yellow, pixels(frame))
                self.assertEqual(state.rgb, (255,255,0))
                self.assertEqual(frame == render_pixels(state,style,.5), level == 100)
            for charging in (False,None):
                frame = render_pixels(State(45,charging,rgb=(255,255,0)),style,1)
                self.assertIn(yellow, pixels(frame))
                self.assertNotIn(green, pixels(frame))

    def test_full_unknown_charging(self):
        for style in ('mouse','battery'):
            unknown=State(battery=100,charging=None,rgb=(0,255,0))
            off=State(battery=100,charging=False,rgb=unknown.rgb)
            self.assertFalse(full_charge(unknown))
            self.assertEqual(render_pixels(unknown,style,0),render_pixels(off,style,1))

    def test_full_undock_transition(self):
        from dataclasses import replace
        docked=State(battery=100,charging=True,rgb=(0,255,0))
        undocked=replace(docked,charging=False)
        for style in ('mouse','battery'):
            self.assertNotEqual(render_pixels(docked,style,0),render_pixels(undocked,style,0))
            self.assertEqual(render_pixels(undocked,style,0),render_pixels(undocked,style,1))
        self.assertFalse(full_charge(undocked))

    def test_full_drop_transition(self):
        from dataclasses import replace
        full=State(battery=100,charging=True,rgb=(0,255,0))
        lower=replace(full,battery=252*100/255)
        self.assertFalse(full_charge(lower))
        self.assertTrue(animation_needed(lower))
        for style in ('mouse','battery'):
            self.assertNotEqual(render_pixels(lower,style,.2),render_pixels(lower,style,1.2))

    def test_checkmark_inside_fill(self):
        for style in ('mouse','battery'):
            plain=render_pixels(State(battery=100,charging=False,rgb=(0,255,0)),style,0)
            marked=render_pixels(State(battery=100,charging=True,rgb=(0,255,0)),style,0)
            changed=[i for i in range(0,len(plain),4) if plain[i:i+4]!=marked[i:i+4]]
            self.assertTrue(changed)
            for i in changed:
                self.assertEqual(plain[i:i+4],bytes((0,255,0,255)))
                self.assertEqual(marked[i:i+4],bytes((0,0,0,255)))

    def test_full_no_animation_refresh(self):
        full=State(battery=100,charging=True)
        self.assertFalse(animation_needed(full))
        self.assertFalse(refresh_needed(full,True,False))
        self.assertTrue(refresh_needed(State(battery=99,charging=True),True,False))

    def test_full_tray_recovery(self):
        full=State(battery=100,charging=True)
        self.assertTrue(refresh_needed(full,False,False))
        self.assertTrue(refresh_needed(full,True,True))
        self.assertTrue(refresh_needed(full,False,True))

    def test_icon_previews_distinct_even_when_disconnected(self):
        for snapshot in (State(), State(54,False)):
            frames = {render_pixels(snapshot,style,0) for style in ('mouse','battery','percentage')}
            self.assertEqual(len(frames),3)
