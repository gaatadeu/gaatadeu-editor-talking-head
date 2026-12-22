import subprocess, glob, os, json, sys
from PIL import Image, ImageDraw, ImageFont
B = "/tmp/claude-0/s/532775324199/scratchpad/bruto"
arqs = sorted(glob.glob(f"{B}/birols/*.mov")) + sorted(glob.glob(f"{B}/extras/*.mov"))
f = ImageFont.truetype(glob.glob("/usr/share/fonts/**/DejaVuSans.ttf", recursive=True)[0], 15)
tiles = []; info = {}
for a in arqs:
    j = json.loads(subprocess.run(["ffprobe","-v","error","-print_format","json","-show_streams","-show_format",a],capture_output=True,text=True).stdout)
    v=[s for s in j["streams"] if s["codec_type"]=="video"][0]; d=float(j["format"]["duration"])
    rot=0
    for sd in v.get("side_data_list",[]):
        if "rotation" in sd: rot=int(sd["rotation"])
    nome = os.path.basename(a).replace("Vídeo_16-12-2026_","").replace(".mov","")
    info[nome]=dict(dur=round(d,1),w=v["width"],h=v["height"],rot=rot,fps=v["r_frame_rate"])
    row=[]
    for fr in (0.2,0.5,0.8):
        p=subprocess.run(["ffmpeg","-v","error","-ss",str(d*fr),"-i",a,"-frames:v","1","-vf","scale=240:240:force_original_aspect_ratio=decrease,pad=240:240:(ow-iw)/2:(oh-ih)/2","-f","image2pipe","-vcodec","png","-"],capture_output=True)
        import io; row.append(Image.open(io.BytesIO(p.stdout)).convert("RGB"))
    t=Image.new("RGB",(720,262),(20,20,20)); 
    for i,im in enumerate(row): t.paste(im,(i*240,22))
    ImageDraw.Draw(t).text((4,2),f"{nome}  {d:.1f}s  {v['r_frame_rate']} rot{rot}",font=f,fill=(255,255,0))
    tiles.append(t)
json.dump(info,open(f"{B}/../edit/broll_info.json","w"),indent=0)
for k in range(0,len(tiles),16):
    sh=Image.new("RGB",(720*4,262*4))
    for i,t in enumerate(tiles[k:k+16]): sh.paste(t,((i%4)*720,(i//4)*262))
    sh.save(f"{B}/../edit/fichas/broll_{k//16}.jpg",quality=80)
print(len(tiles))
