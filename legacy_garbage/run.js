const cp = require('child_process');
const fs = require('fs');
try {
  const out = cp.execSync('node C:/Users/DELL/.gemini/antigravity/get-shit-done/bin/gsd-tools.cjs init new-project').toString();
  fs.writeFileSync('output.json', out, 'utf-8');
} catch (e) {
  fs.writeFileSync('output.json', e.toString() + ' ' + (e.stdout ? e.stdout.toString() : ''), 'utf-8');
}
