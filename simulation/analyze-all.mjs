import { PNG } from 'pngjs';
import fs from 'fs';
import path from 'path';

const dir = 'screenshots';
const files = fs.readdirSync(dir).filter(f => f.endsWith('.png'));

for (const file of files.sort()) {
  const fp = path.join(dir, file);
  const data = fs.readFileSync(fp);
  const png = PNG.sync.read(data);
  const total = png.width * png.height;
  
  let white = 0, bg = 0, gray = 0, dark = 0, blue = 0, red = 0, border = 0, floor = 0;
  
  for (let i = 0; i < total; i++) {
    const idx = i * 4;
    const r = png.data[idx], g = png.data[idx+1], b = png.data[idx+2];
    const maxDiff = Math.max(Math.abs(r-g), Math.abs(g-b), Math.abs(r-b));
    
    if (r > 250 && g > 250 && b > 250) { white++; continue; }
    if (r > 240 && g > 235 && b > 230) { bg++; continue; } // canvas bg ~#f4f5ef
    if (r < 20 && g < 20 && b < 20) { dark++; continue; }
    if (maxDiff <= 4) {
      // warm gray → check if it's border or floor
      if (r > 200 && r < 220) border++;
      else if (r > 235) floor++; // floor = ~#f5f4eb ≈ rgb(245,244,235)
      else gray++;
      continue;
    }
    
    if (b > r + 20 && b > g + 20) blue++;
    if (r > b + 20 && r > g + 20) red++;
  }
  
  const pct = n => (n / total * 100).toFixed(2);
  const hasFighters = blue > 1000 && red > 1000;
  const hasBorder = border > 100;
  
  console.log(`${hasFighters ? '✅' : '⬜'} ${hasBorder ? '🔘' : '  '} | ${file.padEnd(45)} | bg:${pct(bg)}% | floor:${pct(floor)}% | border:${pct(border)}% | gray:${pct(gray)}% | B:${pct(blue)}% | R:${pct(red)}%`);
}
