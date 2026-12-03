set -e
cd "$(dirname "$0")"; mkdir -p seg
TOTAL=$((32*240)); CH=960
run(){ k=$1; i0=$((k*CH)); i1=$((i0+CH)); d=chunk$k; rm -rf $d
  node render.cjs $d $i0 $i1
  ffmpeg -y -hide_banner -loglevel error -framerate 240 -i $d/s%05d.png -vf "tmix=frames=4:weights='1 1 1 1',select='eq(mod(n\,4)\,3)',setpts=N/(60*TB),scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -r 60 -c:v libx264 -preset slow -crf 15 -tune film -colorspace bt709 -color_primaries bt709 -color_trc bt709 seg/seg$k.mp4
  rm -rf $d; echo "chunk $k done"; }
N=$((TOTAL/CH))
for k in $(seq 0 $((N-1))); do run $k & if (( (k+1) % 3 == 0 )); then wait; fi; done; wait
rm -f seg/list.txt; for k in $(seq 0 $((N-1))); do echo "file 'seg$k.mp4'" >> seg/list.txt; done
ffmpeg -y -hide_banner -loglevel error -f concat -safe 0 -i seg/list.txt -c copy video.mp4
ffmpeg -y -hide_banner -loglevel error -i video.mp4 -i mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -t 32 -movflags +faststart anka-market-shelving-en-1080p60.mp4
echo ALL DONE
