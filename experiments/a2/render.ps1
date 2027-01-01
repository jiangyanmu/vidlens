$ErrorActionPreference="Stop"
Set-Location "$PSScriptRoot/../.."
New-Item -ItemType Directory -Force output/a2 | Out-Null
function Render-Scene($mode,$frames) {
  & .tools/godot/Godot_v4.8-stable_win64_console.exe --path experiments/a2 --fixed-fps 30 --disable-vsync --write-movie "$PWD/output/a2/$mode.avi" --quit-after $frames -- $mode
  if ($LASTEXITCODE) { throw "Godot" }
  if ($frames -eq 2) {
    ffmpeg -v error -y -i "output/a2/$mode.avi" -frames:v 1 "output/a2/$mode.png"
  } else {
    ffmpeg -v error -y -i "output/a2/$mode.avi" -an -vf "scale=in_range=full:out_range=limited,format=yuv420p" -c:v libx264 -crf 15 "output/a2/$mode.mp4"
  }
  if ($LASTEXITCODE) { throw "encode" }
}
foreach ($m in 'pose','bind','limit','parts') { Render-Scene $m 2 }
if ($args -contains "static") { exit }
$timer=[Diagnostics.Stopwatch]::StartNew()
foreach ($m in 'clean','fx','rig') { Render-Scene $m 103 }
ffmpeg -v error -y -i output/a2/clean.mp4 -vf "select='eq(n,0)+eq(n,18)+eq(n,26)+eq(n,32)+eq(n,37)+eq(n,41)+eq(n,46)+eq(n,60)+eq(n,102)',scale=384:216,tile=3x3" -frames:v 1 output/a2/sheet.png
if ($LASTEXITCODE) {throw "sheet"}
ffmpeg -v error -y -i output/v4/clean.mp4 -i output/a2/clean.mp4 -filter_complex "hstack,scale=1920:540" -an -crf 16 output/a2/pair.mp4
if ($LASTEXITCODE) {throw "pair"}
ffmpeg -v error -y -i output/borrowed_spring_v3.mp4 -i output/v4/fx.mp4 -i output/a2/fx.mp4 -filter_complex "[0:v]trim=start_frame=984:end_frame=1087,setpts=PTS-STARTPTS[v];[v][1:v][2:v]hstack=inputs=3:shortest=1,scale=1920:360" -an -crf 16 output/a2/trio.mp4
if ($LASTEXITCODE) {throw "trio"}
$timer.Elapsed.TotalSeconds
