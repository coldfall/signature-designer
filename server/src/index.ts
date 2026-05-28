import express, { Request, Response, NextFunction } from 'express';
import fs from 'fs';
import path from 'path';
import crypto from 'crypto';
import multer from 'multer';
import sharp from 'sharp';
import { execFileSync } from 'child_process';
import { tmpdir } from 'os';
import { join } from 'path';

// ========== Configuration ==========
const PORT = parseInt(process.env.PORT || '3000', 10);
const SIGNPAD_DIR = process.env.SIGNPAD_DIR || path.join(__dirname, '..', 'signpad');
const TEMPLATE_PATH = process.env.TEMPLATE_PATH || path.join(__dirname, '..', 'templates', 'signpad-template.html');
const BASE_URL = process.env.BASE_URL || 'https://signcreator.wedigitals.cn';

// ========== App Setup ==========
const app = express();
app.use(express.json({ limit: '5mb' }));

// ========== Multer (for /api/trace file upload) ==========
const upload = multer({ dest: tmpdir(), limits: { fileSize: 5 * 1024 * 1024 } });

// ========== Ensure signpad directory exists ==========
if (!fs.existsSync(SIGNPAD_DIR)) {
  fs.mkdirSync(SIGNPAD_DIR, { recursive: true });
  console.log(`[signpad] Created signpad directory: ${SIGNPAD_DIR}`);
}

// ========== Static file serving for signpad HTML files ==========
app.use('/signpad', express.static(SIGNPAD_DIR, {
  maxAge: '1d',
  setHeaders: (res) => {
    res.set('Content-Type', 'text/html; charset=utf-8');
  }
}));

// ========== Health Check ==========
app.get('/api/health', (_req: Request, res: Response) => {
  const files = fs.readdirSync(SIGNPAD_DIR).filter(f => f.endsWith('.html'));
  res.json({
    status: 'ok',
    uptime: process.uptime(),
    signpadCount: files.length
  });
});

// ========== Generate Signpad ==========
app.post('/api/generate', (req: Request, res: Response) => {
  try {
    const { signature_image, signature_name, sample_strokes, brush_radius, aspect_ratio,
            image_width, image_height } = req.body;

    // Validate
    if (!signature_image) {
      res.status(400).json({
        status: 'error',
        code: 'MISSING_IMAGE',
        message: '请求体中缺少 signature_image 字段（签名图片 base64）'
      });
      return;
    }

    // Read template
    let template: string;
    try {
      template = fs.readFileSync(TEMPLATE_PATH, 'utf-8');
    } catch (err) {
      console.error('[signpad] Template read error:', err);
      res.status(500).json({
        status: 'error',
        code: 'TEMPLATE_ERROR',
        message: '模板文件读取失败'
      });
      return;
    }

    // Replace placeholders
    const name = signature_name || '签名练习';
    const imgSrc = signature_image.startsWith('data:')
      ? signature_image
      : `data:image/png;base64,${signature_image}`;

    const sampleDataStr = Array.isArray(sample_strokes)
      ? JSON.stringify(sample_strokes)
      : '[]';

    const brushVal = brush_radius || 0.025;
    const ratioVal = aspect_ratio || '2 / 1';
    const imgW = image_width || 750;
    const imgH = image_height || 375;

    const html = template
      .replace('__SIGNATURE_IMAGE__', imgSrc)
      .replace('__SIGNATURE_NAME__', name)
      .replace('__SAMPLE_STROKES__', sampleDataStr)
      .replace('__BRUSH_RADIUS__', String(brushVal))
      .replace('__ASPECT_RATIO__', String(ratioVal))
      .replace('__IMG_WIDTH__', String(imgW))
      .replace('__IMG_HEIGHT__', String(imgH));

    // Generate filename: unix timestamp + 6 random digits
    const timestamp = Math.floor(Date.now() / 1000).toString();
    const randomDigits = crypto.randomInt(0, 1000000).toString().padStart(6, '0');
    const filename = `${timestamp}${randomDigits}.html`;

    // Write file
    const filePath = path.join(SIGNPAD_DIR, filename);
    try {
      fs.writeFileSync(filePath, html, 'utf-8');
    } catch (err) {
      console.error('[signpad] File write error:', err);
      res.status(500).json({
        status: 'error',
        code: 'WRITE_ERROR',
        message: '生成文件写入 signpad 目录失败'
      });
      return;
    }

    const url = `${BASE_URL}/signpad/${filename}`;
    console.log(`[signpad] Generated: ${filename} -> ${url}`);

    res.json({
      status: 'success',
      url,
      filename
    });

  } catch (err) {
    console.error('[signpad] Unexpected error:', err);
    res.status(500).json({
      status: 'error',
      code: 'INTERNAL_ERROR',
      message: '服务器内部错误'
    });
  }
});

// ========== Bitmap to SVG Trace ==========
// POST /api/trace
// Body: JSON { "image": "base64_png_data" }  or  multipart/form-data with "image" field
//
// Uses potrace (must be installed on system) to convert B&W bitmap to SVG.
// Pipeline: input PNG → sharp preprocess to B&W PGM → potrace → SVG
//
// Install potrace on server:
//   CentOS/RHEL:  yum install potrace
//   Ubuntu/Debian: apt install potrace
// =============================================================================

app.post('/api/trace', upload.single('image'), async (req: Request, res: Response) => {
  let pgmPath: string | null = null;
  let svgPath: string | null = null;

  try {
    // --- 1. Get image data ---
    let inputBuf: Buffer;

    if (req.file) {
      // multipart/form-data upload
      inputBuf = fs.readFileSync(req.file.path);
      fs.unlinkSync(req.file.path); // cleanup immediately
    } else if (req.body.image) {
      // base64 JSON payload
      const base64Data = req.body.image.replace(/^data:image\/\w+;base64,/, '');
      inputBuf = Buffer.from(base64Data, 'base64');
    } else {
      res.status(400).json({
        status: 'error',
        code: 'NO_IMAGE',
        message: '请上传图片（multipart/form-data "image" 字段）或提供 base64 数据（JSON {"image":"base64..."}）'
      });
      return;
    }

    // --- 2. Preprocess with sharp: convert to pure B&W PGM ---
    const tmpDir = tmpdir();
    const id = crypto.randomBytes(8).toString('hex');
    pgmPath = join(tmpDir, `trace_${id}.pgm`);
    svgPath = join(tmpDir, `trace_${id}.svg`);

    const preprocessed = await sharp(inputBuf)
      .greyscale()
      .normalize()
      .threshold(128)          // pure B&W
      .flatten({ background: '#ffffff' })
      .raw()                   // raw pixel data (grayscale, 8-bit)
      .toBuffer();

    const { width, height } = await sharp(inputBuf)
      .greyscale()
      .normalize()
      .threshold(128)
      .flatten({ background: '#ffffff' })
      .metadata();

    // Write PBM/PGM file manually (P5 = binary PGM, potrace supports it)
    const header = `P5\n${width} ${height}\n255\n`;
    fs.writeFileSync(pgmPath!, Buffer.concat([Buffer.from(header), preprocessed]));

    console.log(`[trace] Preprocessed to PGM: ${pgmPath}`);

    // --- 3. Run potrace ---
    // potrace options:
    //   -s          output SVG
    //   -o <file>   output file
    //   --opaque    treat black as foreground (default)
    //   -a <n>      algorithm parameter (0-1.33, default 1.0)
    //   -t <n>      turn off curve optimization threshold
    //   --svg        output SVG (redundant with -s)
    const turnpolicy = req.body.turnpolicy || 'black';
    const alphamax = req.body.alphamax || '1.0';
    const opticurve = req.body.opticurve !== 'false';

    try {
      const potraceArgs = [
        '-s',                          // SVG output
        '-o', svgPath,                 // output path
        '--opaque',                    // black = foreground
        '-a', String(alphamax),       // curve smoothness
        turnpolicy === 'black' ? '--blacklevel=0.5' : '',
        opticurve ? '' : '--no-optimize',
        pgmPath
      ].filter(Boolean);

      console.log(`[trace] Running potrace: ${potraceArgs.join(' ')}`);
      const stdout = execFileSync('potrace', potraceArgs, { encoding: 'utf-8', timeout: 30000 });
      if (stdout) console.log(`[trace] potrace stdout: ${stdout}`);
    } catch (e: any) {
      console.error('[trace] potrace failed:', e.message || e);
      // Try to read stderr
      const errMsg = e.stderr ? e.stderr.toString() : e.message;
      res.status(500).json({
        status: 'error',
        code: 'POTRACE_FAILED',
        message: `potrace 执行失败: ${errMsg}`,
        hint: '请确保服务器已安装 potrace：yum install potrace 或 apt install potrace'
      });
      return;
    }

    // --- 4. Read SVG result ---
    if (!fs.existsSync(svgPath!)) {
      res.status(500).json({
        status: 'error',
        code: 'SVG_NOT_CREATED',
        message: 'SVG 文件未生成，potrace 可能失败'
      });
      return;
    }

    let svgContent = fs.readFileSync(svgPath!, 'utf-8');

    // --- 5. Post-process SVG ---
    // - Remove XML declaration (optional)
    // - Ensure black strokes, white background
    // - Add viewBox if missing
    svgContent = postProcessSvg(svgContent, req.body);

    // --- 6. Return result ---
    const response: any = {
      status: 'success',
      svg: svgContent,
      // Also return base64 for convenience
      svg_base64: Buffer.from(svgContent).toString('base64')
    };

    // Optionally save SVG to file
    if (req.body.save === 'true') {
      const saveDir = req.body.save_dir || SIGNPAD_DIR;
      const saveName = req.body.save_name || `trace_${id}.svg`;
      const savePath = join(saveDir, saveName);
      fs.writeFileSync(savePath, svgContent, 'utf-8');
      response.saved_path = savePath;
      response.saved_url = `${BASE_URL}/signpad/${saveName}`;
    }

    res.json(response);

  } catch (err: any) {
    console.error('[trace] Unexpected error:', err);
    res.status(500).json({
      status: 'error',
      code: 'INTERNAL_ERROR',
      message: `服务器内部错误: ${err.message}`
    });
  } finally {
    // Cleanup temp files
    try { if (pgmPath && fs.existsSync(pgmPath)) fs.unlinkSync(pgmPath); } catch {}
    try { if (svgPath && fs.existsSync(svgPath)) fs.unlinkSync(svgPath); } catch {}
  }
});

/**
 * Post-process traced SVG:
 * - Ensure black fills/strokes
 * - Set appropriate viewBox
 * - Remove unnecessary metadata
 */
function postProcessSvg(svg: string, options: any): string {
  let result = svg;

  // Ensure XML namespace
  if (!result.includes('xmlns=')) {
    result = result.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"');
  }

  // Set background to white, fill to black
  result = result.replace(/fill="[^"]*"/g, (match) => {
    if (match.includes('#FFF') || match.includes('#fff') || match.includes('white')) return 'fill="black"';
    if (match.includes('none')) return 'fill="black"';
    return match;
  });

  // Remove fill-opacity if present (make fully opaque)
  result = result.replace(/fill-opacity="[^"]*"/g, '');

  // Set stroke to none (filled paths look better for signatures)
  result = result.replace(/stroke="[^"]*"/g, 'stroke="none"');

  // Custom viewBox
  if (options.viewBox) {
    result = result.replace(/viewBox="[^"]*"/, `viewBox="${options.viewBox}"`);
  }

  // Custom width/height
  if (options.width) {
    result = result.replace(/width="[^"]*"/, `width="${options.width}"`);
  }
  if (options.height) {
    result = result.replace(/height="[^"]*"/, `height="${options.height}"`);
  }

  return result;
}

// ========== Error Handler ==========
app.use((err: Error, _req: Request, res: Response, _next: NextFunction) => {
  console.error('[signpad] Unhandled error:', err);
  res.status(500).json({
    status: 'error',
    code: 'INTERNAL_ERROR',
    message: '服务器内部错误'
  });
});

// ========== Start Server ==========
app.listen(PORT, () => {
  console.log(`[signpad] Server running on port ${PORT}`);
  console.log(`[signpad] Signpad directory: ${SIGNPAD_DIR}`);
  console.log(`[signpad] Template path: ${TEMPLATE_PATH}`);
  console.log(`[signpad] Base URL: ${BASE_URL}`);
  console.log(`[signpad] /api/trace endpoint enabled (requires potrace installed)`);
});
