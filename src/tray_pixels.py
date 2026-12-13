"""Platform independent tray pixel rendering and tooltip formatting."""
from battery import percentage


def tooltip(snapshot):
    return '' if snapshot.battery is None else f'Remaining Battery: {percentage(snapshot.battery)}%'

def full_charge(snapshot):
    return snapshot.battery == 100 and snapshot.charging is True

def animation_needed(snapshot):
    return snapshot.charging is True and snapshot.battery is not None and not full_charge(snapshot)

def refresh_needed(snapshot, registered, pending):
    return not registered or pending or animation_needed(snapshot)

def render_pixels(snapshot,style,now):
    battery = snapshot.battery
    battery_rgb = (0, 255, 0) if snapshot.charging is True else snapshot.rgb
    n=32; pixels=bytearray(n*n*4)
    def rect(x,y,x2,y2,rgb):
        for j in range(y,y2):
            for i in range(x,x2): pixels[(j*n+i)*4:(j*n+i)*4+4]=bytes((*rgb[::-1],255))
    full = full_charge(snapshot)
    fill_pct = percentage(battery)
    if animation_needed(snapshot):
        fill_pct = 100 * ((now % 2.0) / 2.0)
    if style == 'percentage':
        if battery is None:
            rect(0,1,32,31,(26,26,28))
            for x in (4,18):
                rect(x,14,x+10,18,(190,190,190))
        else:
            percentage_icon(rect, snapshot, fill_pct, battery_rgb)
        return bytes(pixels)
    outline=(235,235,235) if battery is not None else (145,145,145)
    if style=='mouse':
        for y in range(1,31):
            for x in range(5,27):
                dy=max(9-y,0,y-22); dx=x-15.5
                if dx*dx+dy*dy<=10.5**2:
                    edge=dx*dx+dy*dy>8.5**2 or y in (1,30)
                    col=outline if edge else battery_rgb if battery is not None and y>=30-round(28*fill_pct/100) else (40,40,40)
                    rect(x,y,x+1,y+1,col)
        rect(6,12,26,14,outline); rect(15,2,17,13,outline); rect(14,5,18,10,(40,40,40)); rect(15,5,17,10,outline)
    else:
        rect(1,7,28,25,(35,35,35)); rect(2,8,27,24,outline); rect(4,10,25,22,(35,35,35)); rect(28,12,31,20,outline)
        if battery is not None: rect(5,11,5+round(19*fill_pct/100),21,battery_rgb)
    if full:
        mark = (0, 0, 0)  # Black on the fixed green charging fill.
        x,y=(11,19) if style=='mouse' else (10,15)
        for i in range(4): rect(x+i,y+i,x+i+2,y+i+2,mark)
        for i in range(7): rect(x+3+i,y+3-i,x+5+i,y+5-i,mark)
    if battery is None:
        x=12 if style=='mouse' else 10
        for i in range(7):
            rect(x+i,12+i,x+i+2,14+i,outline); rect(x+6-i,12+i,x+8-i,14+i,outline)
    return bytes(pixels)


class BatteryAlerts:
    """Latch each alert across missed readings and brief reconnects."""
    def __init__(self):
        self.low = self.full = False

    def check(self, snapshot, config):
        pct = percentage(snapshot.battery)
        if not config['low_alert']:
            self.low = False
        if not config['full_alert']:
            self.full = False
        if pct is None:
            return
        limit = config['low_threshold']
        if pct >= min(100, limit + 3):
            self.low = False
        if pct < 100 or snapshot.charging is False:
            self.full = False
        if config['full_alert'] and full_charge(snapshot) and not self.full:
            self.full = True
            return 'Viper Ultimate is fully charged.'
        if (config['low_alert'] and not self.low and pct <= limit
                and snapshot.charging is False):
            self.low = True
            return f'Viper Ultimate battery is low ({pct}%).'


# Three columns per digit keep 100 legible when Windows scales to 16px.
_DIGITS = (
    (7,5,5,5,7), (2,6,2,2,7), (7,1,7,4,7), (7,1,7,1,7),
    (5,5,7,1,1), (7,4,7,1,7), (7,4,7,5,7), (7,1,2,2,2),
    (7,5,7,5,7), (7,5,7,1,7),
)


def percentage_icon(rect, snapshot, fill, battery_rgb):
    rect(0, 1, 32, 31, (26,26,28))
    text = str(percentage(snapshot.battery))
    width = 2 if len(text) == 3 else 4
    x = 1 if full_charge(snapshot) else (32 - (len(text)*4-1)*width)//2
    for digit in text:
        for row, bits in enumerate(_DIGITS[int(digit)]):
            for col in range(3):
                if bits & (4 >> col):
                    left = x + width*col
                    rect(left,4+row*4,left+width,8+row*4,(255,255,255))
        x += width*4
    rect(2,26,2+round(28*fill/100),30,battery_rgb)
    if full_charge(snapshot):
        # Compact check beside the narrower three-digit number.
        rect(24,4,31,24,(26,26,28))
        for i in range(3):
            rect(24+i,15+i,26+i,17+i,battery_rgb)
        for i in range(4):
            rect(26+i,17-i,28+i,19-i,battery_rgb)
