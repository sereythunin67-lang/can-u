cd "$(dirname "$0")"
for s in A B C D; do rm -rf fr_$s; node render.cjs $s.html fr_$s 60 > log_$s.txt 2>&1
 ffmpeg -y -loglevel error -framerate 60 -i fr_$s/f%05d.jpg -vf "tmix=frames=2,fps=30,vignette=PI/4.5,noise=alls=5:allf=t,eq=contrast=1.05:saturation=1.1" -c:v libx264 -pix_fmt yuv420p -crf 18 scene_$s.mp4; echo "$s done"; done
