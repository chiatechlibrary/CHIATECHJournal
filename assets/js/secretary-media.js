// Render original, silent, open-captioned media from editor-reviewed text.
(() => {
  const panel = document.querySelector('#secretaryMedia');
  if (!panel) return;
  const preview = panel.querySelector('video');
  const download = panel.querySelector('a');
  const captionFile = document.createElement('a');
  captionFile.textContent = 'Download WebVTT captions'; captionFile.download = 'chiatech-summary.vtt';
  captionFile.hidden = true; panel.append(captionFile);
  let objectUrl, captionUrl;
  const clear = () => {
    preview.pause(); preview.removeAttribute('src'); preview.load(); preview.hidden = true;
    download.hidden = true; download.removeAttribute('href');
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    if (captionUrl) URL.revokeObjectURL(captionUrl);
    captionFile.hidden = true; captionFile.removeAttribute('href');
  };
  panel.addEventListener('input', clear);
  panel.addEventListener('click', async event => {
    const button = event.target.closest('[data-export]');
    if (!button || panel.dataset.busy) return;
    const status = panel.querySelector('[role=status]');
    clear();
    let stream;
    try {
      const title = panel.querySelector('input').value.trim();
      const paragraphs = panel.querySelector('textarea').value.trim().split(/\n+/).filter(Boolean);
      if (!title || !paragraphs.length) throw Error('Enter a title and reviewed caption text.');
      panel.dataset.busy = '1';
      const canvas = document.createElement('canvas');
      canvas.width = 1280; canvas.height = 720;
      const ctx = canvas.getContext('2d');
      function wrap(text, font) {
        ctx.font = font;
        const lines = [''];
        for (const word of text.split(/\s+/)) {
          if (ctx.measureText(word).width > 1100) throw Error('Shorten the long word or URL in the caption.');
          const i = lines.length - 1, next = (lines[i] + ' ' + word).trim();
          if (ctx.measureText(next).width > 1100) lines.push(word); else lines[i] = next;
        }
        return lines;
      }
      const heading = wrap(title,'bold 48px Georgia');
      if (heading.length > 3) throw Error('Shorten the title to fit three lines.');
      const slides = [];
      for (const paragraph of paragraphs) {
        const lines = wrap(paragraph,'36px Arial');
        while (lines.length) slides.push(lines.splice(0,5));
      }
      function paint(i) {
        ctx.fillStyle = '#123d35'; ctx.fillRect(0,0,1280,720);
        ctx.fillStyle = '#c7d9aa'; ctx.font = '26px Arial'; ctx.fillText('CHIATECH JOURNAL',72,80);
        ctx.fillRect(72,112,1100,2); ctx.fillStyle = '#ffffff'; ctx.font = 'bold 48px Georgia';
        heading.forEach((s,n) => ctx.fillText(s,72,194+n*57));
        ctx.font = '36px Arial'; slides[i].forEach((s,n) => ctx.fillText(s,72,394+n*48));
        ctx.font = '24px Arial'; ctx.fillText('CHIA TECH SOLUTIONS AND RESOURCES LIMITED',72,661);
      }
      paint(0);
      let blob, ext, captions = 'WEBVTT\n\n';
      if (button.dataset.export === 'png') {
        if (slides.length > 1) throw Error('For a single PNG, use one paragraph that fits five lines.');
        blob = await new Promise(resolve => canvas.toBlob(resolve,'image/png')); ext = 'png';
      } else {
        const mime = ['video/webm;codecs=vp9','video/webm','video/mp4'].find(x => window.MediaRecorder?.isTypeSupported(x));
        if (!mime || !canvas.captureStream) throw Error('Open this desk in a browser with canvas video recording.');
        stream = canvas.captureStream(12);
        const recorder = new MediaRecorder(stream,{mimeType:mime}), chunks = [];
        recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
        const stopped = new Promise((resolve,reject) => { recorder.onstop = resolve; recorder.onerror = reject; });
        const epoch = performance.now();
        recorder.start();
        for (let i=0;i<slides.length;i++) {
          status.textContent = 'Rendering slide ' + (i+1) + ' of ' + slides.length;
          const length = Math.max(4000,slides[i].join(' ').split(/\s+/).length*400);
          const start = performance.now();
          const stamp = t => new Date(t).toISOString().slice(11,23);
          paint(i);
          const timer = setInterval(() => paint(i),200);
          try { await new Promise(resolve => setTimeout(resolve,length)); }
          finally { clearInterval(timer); }
          const end = performance.now();
          captions += stamp(start-epoch)+' --> '+stamp(end-epoch)+'\n'+slides[i].join('\n').replace(/[<>]/g,'')+'\n\n';
        }
        recorder.stop(); await stopped;
        ext = mime.includes('mp4') ? 'mp4' : 'webm'; blob = new Blob(chunks,{type:mime});
      }
      if (!blob?.size) throw Error('The browser returned an empty file.');
      objectUrl = URL.createObjectURL(blob);
      download.href = objectUrl; download.download = 'chiatech-summary.' + ext; download.hidden = false;
      if (ext !== 'png') {
        preview.src = objectUrl; preview.hidden = false;
        captionUrl = URL.createObjectURL(new Blob([captions],{type:'text/vtt'}));
        captionFile.href = captionUrl; captionFile.hidden = false;
      }
      status.textContent = 'Ready for editorial review.';
    } catch(error) { status.textContent = error.message || 'Media export failed.'; }
    finally { stream?.getTracks().forEach(t => t.stop()); delete panel.dataset.busy; }
  });
})();
