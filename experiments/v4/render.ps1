$ErrorActionPreference="Stop"
Set-Location "$PSScriptRoot/../.."
foreach ($mode in "clean","rig","fx") {
  & .tools/godot/Godot_v4.8-stable_win64_console.exe --path experiments/v4 --fixed-fps 30 --disable-vsync --write-movie "$PWD/output/v4/$mode.avi" --quit-after 103 -- $mode
  if ($LASTEXITCODE) { throw "Godot" }
  ffmpeg -v error -y -i "output/v4/$mode.avi" -an -vf "scale=in_range=full:out_range=limited,format=yuv420p" -c:v libx264 -crf 15 "output/v4/$mode.mp4"
  if ($LASTEXITCODE) { throw "encode" }
}
ffmpeg -v error -y -i output/v4/fx.mp4 -vf "select='eq(n,0)+eq(n,18)+eq(n,26)+eq(n,32)+eq(n,37)+eq(n,41)+eq(n,46)+eq(n,60)+eq(n,102)',scale=384:216,tile=3x3" -frames:v 1 output/v4/sheet.png
ffmpeg -v error -y -i output/borrowed_spring_v3.mp4 -i output/v4/fx.mp4 -filter_complex "[0:v]trim=start_frame=984:end_frame=1087,setpts=PTS-STARTPTS[v];[v][1:v]hstack=shortest=1,scale=1920:540" -an -crf 16 output/v4/compare.mp4
