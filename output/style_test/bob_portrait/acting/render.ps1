# Run from the local checkout with the cached voice tracks and phone durations.
$ErrorActionPreference = "Stop"
Push-Location (Resolve-Path (Join-Path $PSScriptRoot "../../../.."))
try {
    New-Item -ItemType Directory -Force -Path build | Out-Null
    python "$PSScriptRoot/mix.py"
    if ($LASTEXITCODE) { throw "Audio mix failed" }
    & .tools/godot/Godot_v4.8-stable_win64_console.exe --path output/style_test/bob_portrait/acting --fixed-fps 30 --disable-vsync --write-movie "$(Join-Path $PWD build/acting.avi)" --quit-after 1800
    if ($LASTEXITCODE) { throw "Godot render failed" }
    ffmpeg -v error -y -i build/acting.avi -i output/style_test/bob_portrait/acting/sound.wav -map 0:v:0 -map 1:a:0 -vf "scale=in_range=full:in_color_matrix=bt601:out_range=limited:out_color_matrix=bt709,format=yuv420p,ass=output/style_test/bob_portrait/acting/story.ass,fade=t=in:st=0:d=0.52,fade=t=out:st=58.62:d=1.38:color=0x101928" -c:a aac -b:a 160k -ar 48000 -pix_fmt yuv420p -c:v libx264 -crf 16 -preset fast -colorspace bt709 -color_trc bt709 -color_primaries bt709 -movflags +faststart -metadata title=借春 output/borrowed_spring_v3.mp4
    if ($LASTEXITCODE) { throw "Encoding failed" }
    if (Test-Path output/borrowed_spring_v2.mp4) {
        ffmpeg -v error -y -i output/borrowed_spring_v2.mp4 -i output/borrowed_spring_v3.mp4 -filter_complex "[0:v][1:v]hstack=inputs=2,select='between(n,120,269)+between(n,390,683)+between(n,849,1086)+between(n,1392,1598)',setpts=N/30/TB,scale=1920:540,ass=output/style_test/bob_portrait/acting/compare.ass[v];[1:a]asplit=4[a][b][c][d];[a]atrim=start_sample=192000:end_sample=432000,asetpts=PTS-STARTPTS[x];[b]atrim=start_sample=624000:end_sample=1094400,asetpts=PTS-STARTPTS[y];[c]atrim=start_sample=1358400:end_sample=1739200,asetpts=PTS-STARTPTS[z];[d]atrim=start_sample=2227200:end_sample=2558400,asetpts=PTS-STARTPTS[w];[x][y][z][w]concat=n=4:v=0:a=1[s]" -map "[v]" -map "[s]" -c:v libx264 -crf 16 -preset fast -c:a aac -b:a 160k -colorspace bt709 -color_trc bt709 -color_primaries bt709 -movflags +faststart output/borrowed_spring_compare_v2_v3.mp4
        if ($LASTEXITCODE) { throw "Comparison failed" }
    }
} finally {
    Pop-Location
}
