import json
from pathlib import Path
import subprocess
r=Path(__file__).resolve().parent
records=[]
for i in (0,1,7):
    folder = r/f'variant-{i}'
    first=sorted(folder.rglob('*.png'))[0]
    out=folder/'probe.mp4'
    command=['ffmpeg','-hide_banner','-loglevel','error','-framerate','15','-start_number',str(int(first.stem)),'-i',str(first.parent/'%04d.png'),'-an','-c:v','h264_nvenc','-pix_fmt','yuv420p','-movflags','+faststart',str(out)]
    with (r/f'encode-{i}.log').open('x') as log:
        subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=45)
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_entries','stream=nb_read_frames,duration,width,height','-of','json',str(out)]))
    subprocess.run(['ffmpeg','-v','error','-i',str(out),'-f','null','-'],check=True,timeout=30)
    records.append({'variant':i,'command':command,'probe':info,'full_decode':'passed'})
(r/'encoding.json').write_text(json.dumps(records,indent=2)+'\n')
print(json.dumps(records,indent=2))
