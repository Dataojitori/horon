// Offline renderer: Node.js, @napi-rs/canvas, FFmpeg (with libwebp), and a Chinese font.
const { createCanvas, GlobalFonts } = require('@napi-rs/canvas');
const fs=require('node:fs'), path=require('node:path'), vm=require('node:vm');
const {spawn}=require('node:child_process');
const output=path.resolve(process.argv[2]||__dirname);
const font=process.env.HORON_CJK_FONT||'/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc';
if(fs.existsSync(font))GlobalFonts.registerFromPath(font);
const cv=createCanvas(960,480);
const document={getElementById:id=>cv,createElement:kind=>createCanvas(1,1)};
const window={};
const sandbox=vm.createContext({document,window,location:{search:'?render=1'},console});
for(const src of ['../snail/anim.js','scene.js']){
 const file=path.resolve(__dirname,src);
 vm.runInContext(fs.readFileSync(file,'utf8'),sandbox,{filename:file});
}
function ff(args){
 const p=spawn('ffmpeg',['-hide_banner','-loglevel','error','-y',...args],{stdio:['pipe','ignore','inherit']});
 const completion=new Promise((r,j)=>{p.on('error',j);p.on('close',c=>c===0?r():j(Error('ffmpeg '+c)));});
 return [p,completion];
}
(async()=>{
 fs.mkdirSync(output,{recursive:true});
 const fps=18, frames=Math.round(window.harnessDuration*fps);
 const mp4=path.join(output,'mail-guard-snail.mp4');
 const [p,done]=ff(['-f','image2pipe','-vcodec','mjpeg','-framerate',String(fps),'-i','-','-an','-c:v','libx264','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',mp4]);
 for(let i=0;i<frames;i++){
  window.harnessFrame(i/fps);
  if(!p.stdin.write(cv.toBuffer('image/jpeg',97)))await new Promise(r=>p.stdin.once('drain',r));
 }
 p.stdin.end();await done;
 const [q,webp]=ff(['-i',mp4,'-vf','fps=15,scale=840:420:flags=lanczos','-c:v','libwebp_anim','-quality','77','-compression_level','4','-loop','0',path.join(output,'mail-guard-snail.webp')]);
 q.stdin.end();await webp;
})().catch(e=>{console.error(e);process.exit(1)});
