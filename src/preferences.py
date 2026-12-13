"""Single-window preferences. Only the visible page owns widgets."""
import copy
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk
import sys

import settings as cfg
from battery import percentage

DARK = ('#17191c', '#202327', '#30343a', '#f5f7fa', '#b4bbc5', '#54ed69', '#233e30', '#41474e')
LIGHT = ('#f4f6f8', '#ffffff', '#e8ecf0', '#182027', '#536170', '#127238', '#dbf3e2', '#d1d8df')
PAGES = ('Battery', 'Lighting', 'Notifications', 'General', 'About')
DEVICES = {'dock': 'Mouse Dock Chroma', 'mouse': 'Viper Ultimate'}
FONT = 'Segoe UI' if sys.platform == 'win32' else 'Helvetica'


def system_dark():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
            return not winreg.QueryValueEx(key, 'AppsUseLightTheme')[0]
    except (ImportError, OSError):
        return False


def set_caption(root,dark,background,foreground):
    """Apply the theme to the native frame and repaint it without changing focus."""
    import ctypes as c
    try:
        user = c.WinDLL("user32")
        ancestor = user.GetAncestor
        ancestor.restype = c.c_void_p
        hwnd = c.c_void_p(ancestor(c.c_void_p(root.winfo_id()),2))  # GA_ROOT
        if not hwnd:
            return

        def attribute(key,value):
            data = c.c_uint(value)
            return c.windll.dwmapi.DwmSetWindowAttribute(hwnd,key,c.byref(data),4)

        if attribute(20,int(dark)):  # DWMWA_USE_IMMERSIVE_DARK_MODE
            attribute(19,int(dark))  # Earlier Windows 10
        if sys.getwindowsversion().build >= 22000:
            for key,color in ((35,background),(36,foreground)):
                attribute(key,int.from_bytes(bytes.fromhex(color[1:]),'little'))
        # Older DWM versions cache the active caption until WM_NCACTIVATE.
        user.GetForegroundWindow.restype = c.c_void_p
        active = int(user.GetForegroundWindow() == hwnd.value)
        user.SendMessageW(hwnd,0x86,1-active,0)
        user.SendMessageW(hwnd,0x86,active,0)
        user.RedrawWindow(hwnd,None,None,0x501)  # invalidate, frame, update now
    except (OSError,AttributeError,tk.TclError):
        pass


def open_window(current, startup, apply, preview, restore, on_root=lambda root: None,
                *, parent=None, on_close=lambda: None, snapshot=lambda: None, preview_icon=lambda style: None,
                send_notice=None):
    root = tk.Toplevel(parent) if parent is not None else tk.Tk()
    on_root(root)
    Preferences(root, current, startup, apply, preview, restore, on_close, snapshot, preview_icon, send_notice)
    if parent is None:
        root.mainloop()
    return root


class Preferences:
    def __init__(self, root, saved, startup, apply, publish, restore, on_close, snapshot, preview_icon, send_notice):
        self.root, self.saved = root, saved
        self.apply, self.publish, self.restore = apply, publish, restore
        self.on_close, self.snapshot = on_close, snapshot
        self.preview_icon = preview_icon
        self.send_notice = send_notice
        self.feedback_timer = None
        self.auto = tk.BooleanVar(root, startup)
        self.device, self.page = 'dock', 'Lighting'
        self.session = self.band = self.timer = None
        self.closed = False
        self.slider_trace = None
        root.title('Mouse and Dock Monitor')
        root.protocol('WM_DELETE_WINDOW', self.close)
        root.bind('<Escape>', lambda event: self.close())
        root.bind('<Destroy>', self.destroyed)
        self.style = ttk.Style(root)
        self.style.theme_use('clam')
        self.load(saved)
        self.draw()
        self.tick()

    def load(self, data):
        self.draft = copy.deepcopy(data)
        self.inputs = {k: tk.StringVar(self.root, str(data[k]))
                       for k in ('poll','charging_poll','reconnect','low_threshold')}
        self.thresholds = [tk.StringVar(self.root, str(n)) for n in data['thresholds']]
        self.flags = {k: tk.BooleanVar(self.root, data[k])
                      for k in ('logging','low_alert','full_alert')}

    def tick(self):
        if self.closed:
            return
        if self.page == 'Battery':
            self.update_status()
        if self.draft['theme'] == 'system' and system_dark() != self.dark:
            self.draw()
        self.timer = self.root.after(1000, self.tick)

    def update_status(self):
        state = self.snapshot()
        text = 'Waiting for a battery reading'
        if state and state.battery is not None:
            status = {True:'Charging', False:'On battery', None:'Charging unknown'}[state.charging]
            if state.charging and state.battery == 100:
                status = 'Fully charged'
            text = f'{percentage(state.battery)}%   ·   {status}'
        self.status.configure(text=text)

    def label(self, parent, text, size=10, color=None, bold=False, **kw):
        return tk.Label(parent, text=text, bg=parent['bg'], fg=color or self.fg,
                        font=(FONT,size,'bold' if bold else 'normal'), anchor='w', **kw)

    def button(self, parent, text, command, primary=False):
        return ttk.Button(parent, text=text, command=command,
                          style='Save.TButton' if primary else 'TButton')

    def panel(self):
        panel = tk.Frame(self.body, bg=self.surface, padx=16, pady=8,
                         highlightthickness=1, highlightbackground=self.edge)
        panel.pack(fill='x', pady=(0,12))
        return panel

    def row(self, panel, text):
        row = tk.Frame(panel, bg=self.surface)
        row.pack(fill='x', pady=5)
        self.label(row,text).pack(side='left',pady=3)
        return row

    def select(self, parent, values, value, change, width=21):
        field = ttk.Combobox(parent, values=values, state='readonly', width=width,
                             font=(FONT,10))
        field.set(value)
        field.pack(side='right')
        field.bind('<<ComboboxSelected>>', lambda e: change(field.get()))
        return field

    def draw(self):
        self.leave()
        for child in self.root.winfo_children():
            child.destroy()
        theme = self.draft['theme']
        self.dark = system_dark() if theme == 'system' else theme == 'dark'
        palette = DARK if self.dark else LIGHT
        self.bg,self.surface,self.control,self.fg,self.muted,self.accent,self.tint,self.edge = palette
        root = self.root
        root.configure(bg=self.bg)
        st = self.style
        st.configure('TButton',font=(FONT,10),padding=(11,6),foreground=self.fg,
                     background=self.control, bordercolor=self.edge,
                     lightcolor=self.control, darkcolor=self.control)
        st.map('TButton',background=[('active',self.tint)],foreground=[('active',self.accent)])
        st.configure('Save.TButton',background=self.accent,foreground=self.bg,
                     lightcolor=self.accent,darkcolor=self.accent,bordercolor=self.accent)
        st.configure('TCombobox',padding=6,arrowcolor=self.fg,background=self.control,
                     bordercolor=self.edge,lightcolor=self.control,darkcolor=self.control)
        st.map('TCombobox',fieldbackground=[('readonly',self.control)],
               foreground=[('readonly',self.fg)],selectbackground=[('readonly',self.control)],
               selectforeground=[('readonly',self.fg)])
        side = tk.Frame(root,bg=self.surface,width=190)
        side.pack(side='left',fill='y')
        side.pack_propagate(False)
        self.label(side,'Mouse and Dock Monitor',10,self.fg,True,wraplength=165,justify='left').pack(anchor='w',padx=12,pady=24)
        self.nav = {}
        for name, glyph in zip(PAGES, ('\ue83f','\ue706','\ue7f4','\ue713','\ue946')):
            # Sibling widgets keep the Windows button painter off the glyph.
            row = tk.Frame(side, bg=self.surface)
            row.pack(fill='x',padx=9,pady=2)
            button = tk.Button(row,text=name,anchor='w',font=(FONT,11),padx=8,pady=10,
                               relief='flat',bd=0,highlightthickness=0,
                               activebackground=self.tint,activeforeground=self.accent,
                               command=lambda n=name:self.show(n))
            if sys.platform == 'win32':
                symbol = tk.Label(row,text=glyph,font=('Segoe MDL2 Assets',12),bd=0,padx=8)
                symbol.pack(side='left',fill='y')
                symbol.bind('<ButtonRelease-1>',lambda event,btn=button:btn.invoke())
            button.pack(fill='x',expand=True)
            self.nav[name] = row
            row.bind('<Enter>',lambda event,n=name:self.paint_nav(n,True))
            row.bind('<Leave>',lambda event,n=name:self.paint_nav(n,False))
        self.label(side,'v0.8.0',9,self.muted).pack(side='bottom',anchor='w',padx=22,pady=20)
        foot = tk.Frame(root,bg=self.surface,padx=20,pady=14)
        foot.pack(side='bottom',fill='x')
        self.button(foot,'Restore defaults',self.defaults).pack(side='left')
        self.button(foot,'Done',lambda:self.save(close=True),True).pack(side='right')
        self.save_button = self.button(foot,'Save',self.save)
        self.save_button.pack(side='right',padx=(0,10))
        self.feedback = self.label(side,'',9,self.accent)
        self.feedback.pack(side='bottom',anchor='w',padx=22)
        self.button(foot,'Cancel',self.close).pack(side='right',padx=10)
        self.body = tk.Frame(root,bg=self.bg,padx=22,pady=14)
        self.body.pack(fill='both',expand=True)
        self.show(self.page)
        if sys.platform == 'win32':
            root.update_idletasks()
            set_caption(root,self.dark,self.bg,self.fg)

    def paint_nav(self,name,hover):
        row = self.nav[name]
        active = hover or name == self.page
        bg = self.tint if active else self.surface
        row.configure(bg=bg)
        for widget in row.winfo_children():
            widget.configure(bg=bg,fg=self.accent if active else self.fg)

    def leave(self):
        if self.slider_trace:
            level, token = self.slider_trace
            level.trace_remove('write', token)
            self.slider_trace = None
        if self.session:
            self.session.finish(True)
            self.session = None
        if self.band is not None:
            self.restore()
            self.band = None

    def show(self, page):
        if self.page == 'Battery' and page != 'Battery' and not self.read_bands():
            return
        self.leave()
        self.page = page
        for name in self.nav:
            self.paint_nav(name,False)
        for child in self.body.winfo_children():
            child.destroy()
        self.label(self.body,page,19,bold=True).pack(anchor='w',pady=(0,12))
        getattr(self,page.lower())()
        self.body.update_idletasks()
        self.root.minsize(max(790,self.body.winfo_reqwidth()+190),
                          max(565,self.body.winfo_reqheight()+72))

    def read_bands(self):
        try:
            values = [int(x.get()) for x in self.thresholds]
            cfg.validate(dict(self.draft,thresholds=values))
        except ValueError:
            messagebox.showerror('Battery colors','Enter four whole percentages from 1 to 99, highest first.',parent=self.root)
            return False
        self.draft['thresholds'] = values
        return True

    def bar(self, parent):
        bar = tk.Canvas(parent,height=38,bg=parent['bg'],highlightthickness=0)
        bar.pack(fill='x',expand=True,pady=4)
        def resize(event):
            bar.delete('all')
            start = 0
            for limit,color in zip([*reversed(self.draft['thresholds']),100],reversed(self.draft['colors'])):
                x = round(event.width*limit/100)
                bar.create_rectangle(start,2,x,14,fill=color,outline='')
                if 4 <= limit <= 96:
                    bar.create_text(x,27,text=f'{limit}%',fill=self.muted,font=(FONT,9))
                start = x
        bar.bind('<Configure>',resize)

    def swatch(self, parent, value, change):
        def choose():
            result = colorchooser.askcolor(button['bg'],parent=self.root)[1]
            if result:
                button.configure(bg=result)
                change(result)
        button = tk.Button(parent,bg=value,width=4,relief='flat',bd=0,command=choose)
        button.pack(side='right',padx=6)
        return button

    def entry(self, parent, var):
        tk.Entry(parent,textvariable=var,width=7,justify='center',font=(FONT,10),
                 bg=self.control,fg=self.fg,insertbackground=self.fg,relief='flat',
                 highlightthickness=1,highlightbackground=self.edge).pack(side='right',ipady=4)

    def battery(self):
        self.status = self.label(self.body,'Reading battery…',12,self.accent,True)
        self.status.pack(anchor='w',pady=(0,8))
        self.update_status()
        panel = self.panel()
        self.label(panel,'Polling intervals in seconds',10,self.muted).pack(anchor='w')
        line = tk.Frame(panel,bg=self.surface)
        line.pack(fill='x',pady=5)
        for key,name in [('poll','Battery'),('charging_poll','Charging'),('reconnect','Reconnect')]:
            group = tk.Frame(line,bg=self.surface)
            group.pack(side='left',expand=True,fill='x',padx=4)
            self.label(group,name).pack(side='left')
            self.entry(group,self.inputs[key])
        panel = self.panel()
        self.label(panel,'Shared battery colors',11,bold=True).pack(anchor='w')
        self.bands = []
        for i,color in enumerate(self.draft['colors']):
            row = self.row(panel,'Above (%)' if i<4 else 'Remaining range')
            b = self.button(row,'Preview dock',lambda i=i:self.preview_band(i))
            b.pack(side='right')
            self.bands.append(b)
            self.swatch(row,color,lambda value,i=i:self.color_band(i,value))
            if i<4:
                self.entry(row,self.thresholds[i])

    def color_band(self,i,value):
        self.draft['colors'][i] = value
        if self.band == i:
            self.send_band()

    def send_band(self):
        data = copy.deepcopy(self.draft)
        data['dock_lighting'].update(mode='static',color=data['colors'][self.band])
        self.publish(cfg.Preview('dock',data))

    def preview_band(self,i):
        old = self.band
        if old is not None:
            self.bands[old].configure(text='Preview dock')
            self.leave()
            if old == i:
                return
        if old is None and self.saved['dock_lighting']['mode']=='unmanaged' and not cfg.confirm_preview(self.root,'dock'):
            return
        self.band = i
        self.bands[i].configure(text='Stop preview')
        self.send_band()

    def card(self, parent, key):
        selected = key == self.device
        bg = self.tint if selected else self.surface
        card = tk.Frame(parent,bg=bg,highlightthickness=2,cursor='hand2',takefocus=True,
                        highlightbackground=self.accent if selected else self.edge)
        card.pack(side='left',fill='both',expand=True,padx=(0,8) if key=='dock' else 0)
        icon = tk.Canvas(card,width=64,height=70,bg=bg,highlightthickness=0)
        icon.pack(side='left',padx=6)
        if key=='dock':
            icon.create_polygon(5,49,20,15,48,15,59,49,48,56,16,56,fill='#333941',outline='#838c96')
            icon.create_polygon(16,43,24,22,44,22,49,43,fill='#17191c')
            for x in (29,36):
                icon.create_oval(x,30,x+3,34,fill='#ebc779')
            icon.create_line(6,50,16,56,48,56,59,50,fill=self.accent,width=3)
        else:
            icon.create_oval(14,7,50,62,fill='#333941',outline='#838c96')
            icon.create_line(32,8,32,34,fill='#15191c',width=2)
            icon.create_line(15,34,49,34,fill='#15191c',width=2)
            icon.create_rectangle(30,15,34,26,fill=self.accent)
        self.label(card,DEVICES[key],10,bold=True).pack(anchor='w',pady=(14,0))
        summary = self.label(card,'',9,self.muted)
        summary.pack(anchor='w')
        def switch(event):
            if not selected:
                self.device = key
                self.show('Lighting')
        for widget in [card,*card.winfo_children()]:
            widget.bind('<Button-1>',switch)
        card.bind('<Return>',switch)
        card.bind('<space>',switch)
        return summary

    def lighting(self):
        cards = tk.Frame(self.body,bg=self.bg)
        cards.pack(fill='x',pady=(0,14))
        summaries = {device:self.card(cards,device) for device in DEVICES}
        self.session = session = cfg.LightingDraft(self.device,self.saved,self.draft,self.root,
            self.publish,lambda:cfg.confirm_preview(self.root,self.device))
        light = session.data[session.key]
        disc = session.data['disconnected']
        panel = self.panel()
        def change(values,key,value):
            values[key] = value
            sync()
            session.update()
            indicate()

        def mode_selected(label):
            change(light,'mode',next(k for k,v in cfg.MODES.items() if v==label))

        self.select(self.row(panel,'Lighting mode'),list(cfg.MODES.values()),
                    cfg.MODES[light['mode']],mode_selected)
        line = self.row(panel,'Brightness')
        percent = self.label(line,'',width=6)
        percent.pack(side='right',padx=(8,0))
        level = tk.IntVar(self.root,light['brightness'])
        scale = tk.Scale(line,from_=0,to=100,orient='horizontal',variable=level,showvalue=False,
                         length=305,width=10,sliderlength=18,highlightthickness=0,bd=0,
                         bg=self.accent,activebackground=self.accent,troughcolor=self.edge)
        scale.pack(side='right',pady=6)
        scale.bind('<ButtonRelease-1>',lambda event:session.timer.flush())
        extra = tk.Frame(panel,bg=self.surface)
        extra.pack(fill='x')
        def describe():
            for key,summary in summaries.items():
                data = session.data[key+'_lighting']
                text = cfg.MODES[data['mode']]
                if data['mode'] not in ('unmanaged','off'):
                    text += f"  ·  {data['brightness']}%"
                summary.configure(text=text)
            percent.configure(text='' if light['mode'] in ('unmanaged','off') else f"{light['brightness']}%")

        def slide(*args):
            light['brightness'] = level.get()
            describe()
            if session.active:
                session.timer.schedule()

        def sync():
            describe()
            for child in extra.winfo_children():
                child.destroy()
            mode = light['mode']
            scale.configure(state='disabled' if mode in ('unmanaged','off') else 'normal')
            if mode == 'battery':
                self.label(extra,'Battery colors',10,self.muted).pack(anchor='w')
                self.bar(extra)
                if self.device == 'dock':
                    row = self.row(extra,'When disconnected')
                    if disc['effect']=='breathe':
                        self.swatch(row,disc['color'],lambda v:change(disc,'color',v))
                    self.select(row,['Breathe','Off'],disc['effect'].title(),
                                lambda v:change(disc,'effect',v.lower()),13)
            elif mode in ('static','breathing'):
                row = self.row(extra,'Primary color')
                self.swatch(row,light['color'],lambda v:change(light,'color',v))
                self.label(row,light['color'].upper(),10,self.muted).pack(side='right')
            elif mode == 'unmanaged':
                self.label(extra,'Leaves the current hardware lighting unchanged.',10,self.muted).pack(anchor='w')

        def indicate():
            button.configure(text='Stop preview' if session.active else 'Preview')
            status.configure(text='●  Preview active' if session.active else 'Preview off',
                             fg=self.accent if session.active else self.muted)

        def toggle():
            session.toggle()
            indicate()

        line = tk.Frame(self.body,bg=self.bg)
        line.pack(fill='x')
        status = self.label(line,'')
        status.pack(side='left')
        button = self.button(line,'Preview',toggle)
        button.pack(side='right')
        self.slider_trace = level, level.trace_add('write',slide)
        sync()
        indicate()

    def check(self,panel,label,var):
        tk.Checkbutton(panel,text=label,variable=var,fg=self.fg,bg=self.surface,
                       selectcolor=self.control,activebackground=self.surface,
                       activeforeground=self.accent,font=(FONT,11),padx=6).pack(anchor='w',pady=7)

    def notifications(self):
        panel = self.panel()
        self.check(panel,'Notify me when the battery is low',self.flags['low_alert'])
        self.entry(self.row(panel,'Low battery threshold (%)'),self.inputs['low_threshold'])
        self.check(panel,'Notify me when fully charged',self.flags['full_alert'])
        self.label(self.body,'Windows notification settings and Do not disturb can silence alerts.',
                   10,self.muted,wraplength=470).pack(anchor='w')

        result = self.label(self.body,'',10,self.muted,wraplength=470)
        def test_notice():
            sent = self.send_notice and self.send_notice('This is a test notification from Mouse and Dock Monitor.')
            result.configure(text='Sent to Windows. Check Notification Center if no banner appears.'
                             if sent else 'Windows could not accept the test notification. Try again.')
        self.button(self.body,'Test notification',test_notice).pack(anchor='w',pady=12)
        result.pack(anchor='w')

    def select_icon(self,value):
        self.draft['icon'] = value.lower()
        self.preview_icon(self.draft['icon'])

    def general(self):
        panel = self.panel()
        def theme(value):
            self.draft['theme'] = value.lower()
            self.draw()
        self.select(self.row(panel,'Appearance'),['System','Light','Dark'],
                    self.draft['theme'].title(),theme)
        self.select(self.row(panel,'Tray icon'),['Battery','Mouse','Percentage'],
                    self.draft['icon'].title(),self.select_icon)
        self.check(panel,'Start with Windows',self.auto)
        self.check(panel,'Diagnostic logging',self.flags['logging'])

    def about(self):
        panel = self.panel()
        self.label(panel,'Mouse and Dock Monitor',16,bold=True).pack(anchor='w',pady=6)
        self.label(panel,'Version 0.8.0   ·   Windows x64',11,self.muted).pack(anchor='w')
        self.label(panel,'Wireless Viper Ultimate and Mouse Dock Chroma',11).pack(anchor='w',pady=14)
        self.label(panel,'Brendon Sharpe   ·   Protocol reference: OpenRazer',10,self.muted).pack(anchor='w')
        def visit():
            import webbrowser
            webbrowser.open(
            'https://github.com/brendonsharpe/mouse-and-dock-monitor')
        self.button(panel,'View on GitHub',visit).pack(anchor='w',pady=12)

    def defaults(self):
        self.leave()
        self.load(cfg.DEFAULT)
        self.select_icon(self.draft["icon"])
        self.draw()

    def save(self,close=False):
        if not self.read_bands():
            return
        self.leave()
        try:
            values = {}
            for key, field in self.inputs.items():
                text = field.get().strip()
                if not text.isdecimal() or len(text) > 4:
                    if key == 'low_threshold':
                        raise ValueError('Low battery threshold must be a whole number from 1 to 99.')
                    raise ValueError('Enter polling intervals in whole seconds on the Battery page.')
                values[key] = int(text)
            values.update({k:v.get() for k,v in self.flags.items()})
            saved = cfg.validate(copy.deepcopy(dict(self.draft,**values)))
            self.apply(saved,self.auto.get())
        except (ValueError,OSError) as error:
            self.show(self.page)
            messagebox.showerror('Settings',str(error),parent=self.root)
            return
        self.saved = saved
        if close:
            self.close()
            return
        self.draft = copy.deepcopy(saved)
        self.preview_icon(None)
        self.show(self.page)
        if self.feedback_timer is not None:
            self.root.after_cancel(self.feedback_timer)
        self.feedback.configure(text='Settings saved')
        self.feedback_timer = self.root.after(1800,self.clear_feedback)

    def clear_feedback(self):
        self.feedback_timer = None
        self.feedback.configure(text='')

    def destroyed(self,event):
        if event.widget is self.root and not self.closed:
            self.closed = True
            if self.feedback_timer is not None:
                self.root.after_cancel(self.feedback_timer)
            self.preview_icon(None)
            if self.timer is not None:
                self.root.after_cancel(self.timer)
            self.leave()
            self.restore()
            self.on_close()

    def close(self):
        self.root.destroy()
