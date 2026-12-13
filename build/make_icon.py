"""Generate an original battery icon, without third-party assets."""
import struct
from pathlib import Path

def make_icon(path):
    images=[]
    for n in (16,32,48,256):
        pixels=bytearray()
        for y in reversed(range(n)):
            for x in range(n):
                u,v=(x+.5)/n,(y+.5)/n
                body=.12<=u<.82 and .25<=v<.75
                tip=.82<=u<.94 and .40<=v<.60
                inner=.21<=u<.73 and .34<=v<.66
                pixels.extend((48,210,80,255) if inner else (220,220,220,255) if body or tip else (0,0,0,0))
        mask=bytes(((n+31)//32)*4*n)
        images.append((n,struct.pack('<IiiHHIIiiII',40,n,n*2,1,32,0,len(pixels),0,0,0,0)+pixels+mask))
    offset=6+16*len(images)
    entries=[]
    for n,data in images:
        entries.append(struct.pack('<BBBBHHII',n%256,n%256,0,0,1,32,len(data),offset))
        offset+=len(data)
    Path(path).write_bytes(struct.pack('<HHH',0,1,len(images))+b''.join(entries)+b''.join(data for _,data in images))

if __name__=='__main__':
    make_icon(Path(__file__).resolve().parent/'app.ico')
