import ast
import unittest
from pathlib import Path

class PreviewWiringTests(unittest.TestCase):
    def test_settings_restore_callback(self):
        source=(Path(__file__).resolve().parents[1]/'src'/'monitor.pyw').read_text()
        tree=ast.parse(source)
        call=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id=='cfg' and n.func.attr=='dialog')
        values=[]
        callback=eval(compile(ast.Expression(call.args[4]),'<restore callback>','eval'),{'set_preview':values.append})
        callback()
        self.assertEqual(values,[None])
        self.assertFalse(any(isinstance(n,ast.Name) and n.id=='previews' for n in ast.walk(tree)))

class DialogTests(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        import settings
        from unittest.mock import Mock
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.saved = Mock()
        self.notice = Mock(return_value=True)
        self.events = []
        self.icons = []
        self.window = settings.dialog(settings.DEFAULT,False,self.saved,self.events.append,
                                      lambda:self.events.append(None),parent=self.root,preview_icon=self.icons.append,send_notice=self.notice)
        self.root.update()

    def widgets(self,root):
        for widget in root.winfo_children():
            yield widget
            yield from self.widgets(widget)

    def click(self,root,text,index=0):
        matches = [w for w in self.widgets(root) if w.winfo_class() in ('Button','TButton') and w.cget('text')==text]
        matches[index].invoke()
        self.root.update()

    def edit(self,index):
        win = self.window
        if index:
            title = next(w for w in self.widgets(win)
                         if w.winfo_class() == 'Label' and w.cget('text') == 'Viper Ultimate')
            title.event_generate('<Button-1>')
            self.root.update()
        combos = [w for w in self.widgets(win) if w.winfo_class()=='TCombobox']
        self.assertEqual(len(combos), 2-index)
        combos[0].current(5)
        combos[0].event_generate('<<ComboboxSelected>>')
        self.root.update()
        self.assertFalse(self.events)
        return win

    def test_navigation_retains_draft_until_save(self):
        win = self.edit(0)
        self.click(win,'Preview')
        self.assertEqual(self.events[-1].draft['dock_lighting']['mode'],'spectrum')
        scale = next(w for w in self.widgets(win) if w.winfo_class() == 'Scale')
        scale.set(35)
        self.click(win,'General')
        self.assertIsNone(self.events[-1])
        self.saved.assert_not_called()
        self.click(self.window,'Save')
        self.assertEqual(self.saved.call_args.args[0]['dock_lighting']['mode'],'spectrum')
        self.assertEqual(self.saved.call_args.args[0]['dock_lighting']['brightness'],35)

    def test_parent_cancel_discards_mouse_draft(self):
        win = self.edit(1)
        self.click(win,'General')
        self.click(self.window,'Cancel')
        self.saved.assert_not_called()
        self.assertIsNone(self.events[-1])

    def test_slider_updates_during_drag_and_restores_on_navigation(self):
        import settings
        from controller import Controller
        from tests.test_mouse_lighting import Transport
        from unittest.mock import Mock, patch

        for index, device in enumerate(('dock', 'mouse')):
            self.click(self.window,'Lighting')
            self.events.clear()
            win = self.edit(index)
            scale = next(w for w in self.widgets(win) if w.winfo_class() == 'Scale')
            scale.set(80)
            self.assertFalse(self.events)
            with patch.object(settings, 'confirm_preview', return_value=True):
                self.click(win, 'Preview')
            hardware = Transport()
            worker = Controller(hardware, Mock(), lambda: 'now')
            worker.step(0, settings.DEFAULT, self.events[-1])
            hardware.calls.clear()
            for value in (70, 60, 50):
                scale.set(value)
            self.assertEqual(len(self.events), 1)
            self.root.after(150, self.root.quit)
            self.root.mainloop()
            worker.step(.2, settings.DEFAULT, self.events[-1])
            self.assertEqual(hardware.calls, [(device, 15, 4, bytes((1, 4*index, 128)))])
            scale.set(10)
            scale.event_generate('<ButtonRelease-1>')
            self.root.update()
            self.assertEqual(self.events[-1].draft[device+'_lighting']['brightness'], 10)
            scale.set(0)
            self.click(win, 'Battery')
            self.root.after(150, self.root.quit)
            self.root.mainloop()
            self.assertIsNone(self.events[-1])
            self.saved.assert_not_called()

    def test_theme_rebuild_keeps_edits(self):
        self.click(self.window,'Notifications')
        check = next(w for w in self.widgets(self.window) if w.winfo_class()=='Checkbutton')
        check.invoke()
        self.click(self.window,'General')
        for option in ('Light','System','Dark'):
            theme = next(w for w in self.widgets(self.window) if w.winfo_class()=='TCombobox')
            theme.set(option)
            theme.event_generate('<<ComboboxSelected>>')
            self.root.update()
        self.click(self.window,'Save')
        data = self.saved.call_args.args[0]
        self.assertEqual(data['theme'],'dark')
        self.assertTrue(data['low_alert'])

    def test_navigation_releases_slider_traces(self):
        for _ in range(3):
            slider = next(w for w in self.widgets(self.window) if w.winfo_class()=='Scale')
            name = slider.cget('variable')
            self.click(self.window,'About')
            self.assertFalse(self.root.tk.call('trace','info','variable',name))
            self.click(self.window,'Lighting')

    def test_close_stops_preview(self):
        self.click(self.window,'Preview')
        self.assertIsNotNone(self.events[-1])
        self.window.tk.call(self.window.protocol('WM_DELETE_WINDOW'))
        self.root.update()
        self.assertIsNone(self.events[-1])
        self.saved.assert_not_called()

    def choose_icon(self, name):
        combo = next(w for w in self.widgets(self.window)
                     if w.winfo_class()=='TCombobox' and 'Percentage' in w.cget('values'))
        combo.set(name)
        combo.event_generate('<<ComboboxSelected>>')
        self.root.update()

    def test_icon_preview_save_and_cancel(self):
        self.click(self.window,'General')
        self.choose_icon('Mouse')
        self.assertEqual(self.icons,['mouse'])
        self.saved.assert_not_called()
        self.click(self.window,'Save')
        self.assertTrue(self.window.winfo_exists())
        self.assertEqual(self.saved.call_args.args[0]['icon'],'mouse')
        self.assertIsNone(self.icons[-1])
        self.choose_icon('Percentage')
        self.assertEqual(self.icons[-1],'percentage')
        self.click(self.window,'Cancel')
        self.assertIsNone(self.icons[-1])
        self.saved.assert_called_once()
        self.assertEqual(self.saved.call_args.args[0]['icon'],'mouse')

    def test_second_save_keeps_previous_edits(self):
        self.edit(0)
        self.click(self.window,'Save')
        self.click(self.window,'General')
        self.choose_icon('Percentage')
        self.click(self.window,'Save')
        data = self.saved.call_args.args[0]
        self.assertEqual(data['dock_lighting']['mode'],'spectrum')
        self.assertEqual(data['icon'],'percentage')
        self.assertEqual(self.saved.call_count,2)

    def test_sidebar_glyph_is_outside_button_paint_area(self):
        import sys
        if sys.platform != 'win32':
            self.skipTest('Windows symbol font')
        button = next(w for w in self.widgets(self.window)
                      if w.winfo_class()=='Button' and w.cget('text')=='General')
        row = button.master
        glyph = next(w for w in row.winfo_children() if w.winfo_class()=='Label')
        for event in ('<Enter>','<Leave>'):
            row.event_generate(event)
            self.root.update()
            self.assertTrue(glyph.winfo_ismapped())
            self.assertLessEqual(glyph.winfo_x()+glyph.winfo_width(),button.winfo_x())
            self.assertEqual(glyph['bg'],button['bg'])
            self.assertNotEqual(glyph['fg'],glyph['bg'])

    def test_failed_save_keeps_window_and_preview(self):
        from unittest.mock import patch
        self.click(self.window,'General')
        self.choose_icon('Mouse')
        self.saved.side_effect = OSError('Disk full')
        with patch('tkinter.messagebox.showerror') as error:
            self.click(self.window,'Save')
            error.assert_called_once()
        self.assertTrue(self.window.winfo_exists())
        self.assertEqual(self.icons[-1],'mouse')
        self.click(self.window,'Cancel')
        self.assertIsNone(self.icons[-1])

    def test_done_saves_and_closes(self):
        self.click(self.window,'General')
        self.choose_icon('Mouse')
        self.click(self.window,'Done')
        self.assertFalse(self.window.winfo_exists())
        self.saved.assert_called_once()
        self.assertEqual(self.saved.call_args.args[0]['icon'],'mouse')

    def test_invalid_threshold_blocks_done(self):
        from unittest.mock import patch
        self.click(self.window,'Notifications')
        entry = next(w for w in self.widgets(self.window) if w.winfo_class()=='Entry')
        entry.delete(0,'end')
        entry.insert(0,'57.6')
        with patch('tkinter.messagebox.showerror') as error:
            self.click(self.window,'Done')
            self.assertIn('whole number',error.call_args.args[1])
        self.assertTrue(self.window.winfo_exists())
        self.saved.assert_not_called()

    def test_manual_notice_works_without_enabling_alerts(self):
        self.click(self.window,'Notifications')
        self.click(self.window,'Test notification')
        self.notice.assert_called_once()
        self.assertIn('test notification',self.notice.call_args.args[0])
        self.saved.assert_not_called()
        self.notice.return_value = False
        self.click(self.window,'Test notification')
        self.assertTrue(any('could not accept' in w.cget('text') for w in self.widgets(self.window)
                            if w.winfo_class()=='Label'))


class TrayClickTests(unittest.TestCase):
    def test_primary_click_requests_settings_secondary_opens_menu(self):
        from unittest.mock import Mock
        tree = ast.parse((Path(__file__).resolve().parents[1]/'src'/'monitor.pyw').read_text())
        handler = next(node for node in tree.body if getattr(node,'name',None)=='handle_message')
        env = dict(menu_open=False,closing=False,settings_requested=False,menu=Mock(),TRAY=0x8001)
        exec(compile(ast.Module(body=[handler],type_ignores=[]),'monitor.pyw','exec'),env)
        env['handle_message'](0,env['TRAY'],0,0x202)
        self.assertTrue(env['settings_requested'])
        env['menu'].assert_not_called()
        env['settings_requested'] = False
        env['handle_message'](0,env['TRAY'],0,0x205)
        env['menu'].assert_called_once()
        self.assertFalse(env['settings_requested'])
