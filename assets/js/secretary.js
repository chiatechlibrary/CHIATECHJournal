window.setupPublicationSecretary = function({api,articleForm,blogForm,setAuthors,activatePane,articles,active,sessionToken}) {
  const el = name => document.getElementById('secretary' + name);
  let proposal, mode, records, currentJob = 0;
  const mapping = {
    article_id:'id',article_type:'articleType',title:'title',domain:'domain',language:'language',abstract:'abstract',keywords:'keywords',received:'received',revised:'revised',accepted:'accepted',published:'published',volume:'volume',issue:'issue',issue_title:'issueTitle',elocator:'eLocator',pages:'pages',doi:'doi',doi_status:'doiStatus',license:'license',license_url:'licenseUrl',copyright_holder:'copyrightHolder',html_url:'htmlUrl',pdf_url:'pdfUrl',pdf_download_url:'pdfDownloadUrl',video_title:'videoTitle',video_url:'videoUrl',video_poster_url:'videoPosterUrl',video_caption_url:'videoCaptionUrl',video_transcript_url:'videoTranscriptUrl',authors:'authors'
  };
  function repoFields(r) {
    return {...r,domain:r.portfolio,doi:r.registered_doi,license:r.license_name,pdf_url:r.pdf_reader_url,
      video_title:r.video?.title,video_url:r.video?.url,video_poster_url:r.video?.poster_url,
      video_caption_url:r.video?.captions_vtt_url,video_transcript_url:r.video?.transcript_url};
  }
  function clear() {
    ++currentJob; proposal = null; el('Apply').hidden = true; el('RecordLabel').hidden = true;
    el('Output').textContent = ''; el('Sources').replaceChildren(); el('Status').textContent = '';
  }
  function showResult(result) {
    el('Output').textContent = result.text;
    for (const s of result.sources || []) {
      if (!/^https:\/\//i.test(s.url)) continue;
      const li = document.createElement('li'), a = document.createElement('a');
      a.href = s.url; a.textContent = s.title || s.url; a.target = '_blank'; a.rel = 'noopener noreferrer';
      li.append(a); el('Sources').append(li);
    }
  }
  const call = async data => {
    const r = await api(data);
    if (!r?.ok) throw Error(r?.error || 'The editorial service could not complete the request.');
    return r;
  };
  function selectRecord() {
    const fields = repoFields(records.find(r => r.article_id === el('Record').value));
    const saved = articles().find(a => a.id === fields.article_id);
    proposal = Object.fromEntries(Object.entries(mapping).map(([key, deskKey]) => {
      const value = fields[key];
      return [key, value && (!Array.isArray(value) || value.length) ? value : saved?.[deskKey] ?? ''];
    }));
    mode = 'papers'; el('Apply').hidden = false;
    el('Output').textContent = JSON.stringify(proposal,null,2);
  }
  el('Record').addEventListener('change',selectRecord);
  el('Mode').addEventListener('change',clear);
  for (const operation of ['Run','Daily','Audit']) {
    el(operation).addEventListener('click',async () => {
      if (!active()) return;
      clear();
      const job = currentJob, token = sessionToken();
      const live = () => job === currentJob && active() && sessionToken() === token;
      try {
        el('Status').textContent = 'Working…';
        if (operation === 'Audit') {
          const response = await fetch('/data/pioneer-articles.json',{cache:'no-store'});
          if (!response.ok) throw Error('The repository registry is unavailable.');
          const data = await response.json();
          if (!live()) return;
          records = data.records; const lines = [], options = [];
          const liveRecords = new Map(articles().map(r => [r.id,r]));
          for (const r of records) {
            const v = repoFields(r), registered = liveRecords.get(r.article_id);
            const empty = Object.keys(mapping).filter(k => Array.isArray(v[k]) ? !v[k].length : !v[k]);
            const differences = registered ? Object.entries(mapping).filter(([k,other]) => v[k] && JSON.stringify(v[k]) !== JSON.stringify(registered[other])).map(([k])=>k) : [];
            lines.push('Vol. '+r.volume+' · Issue '+r.issue+' · '+r.article_id+' — '+r.title+'\nRepository blanks: '+(empty.join(', ') || 'none')+'\nDesk comparison: '+(registered ? differences.join(', ') || 'supplied fields agree' : 'no matching record'));
            options.push(new Option(r.article_id+' · '+r.title,r.article_id));
            liveRecords.delete(r.article_id);
          }
          for (const id of liveRecords.keys()) lines.push(id+' — desk only; request repository evidence.');
          el('Record').replaceChildren(new Option('Choose a paper to inspect',''),...options);
          el('Record').firstChild.disabled = true;
          el('RecordLabel').hidden = false; el('Output').textContent = lines.join('\n\n');
          el('Status').textContent = records.length+' repository records compared. Select one below to review its fields.'; return;
        }
        if (operation === 'Daily') {
          const r = await call({action:'secretaryDaily'}); if (!live()) return;
          if (r.brief) showResult(r.brief);
          el('Status').textContent = r.brief ? 'Prepared '+new Date(r.brief.created).toLocaleString() : 'No brief yet. Run refreshSecretaryDailyBrief in the bound Apps Script project.'; return;
        }
        mode = el('Mode').value;
        let brief = el('Brief').value.trim();
        if (!brief) throw Error('Enter a topic or an editorial question.');
        if (mode !== 'research') {
          const form = mode === 'papers' ? articleForm : blogForm;
          const names = [...form.elements].filter(x => x.name && !['checkbox','submit','button'].includes(x.type)).map(x=>x.options ? x.name+' ('+[...x.options].map(o=>o.value).filter(Boolean).join(' | ')+')' : x.name);
          brief += '\nPrepare JSON form fields for '+mode+': '+names.join(', ')+(mode === 'papers' ? ', authors (array of given, family, affiliation, orcid). Leave DOI and DOI status for independent verification.' : '')+'. Use only directly evidenced URLs. Include sources in editorialNotes.';
        }
        const started = await call({action:'secretaryResearch',brief});
        for (let attempt=0;attempt<90;attempt++) {
          await new Promise(resolve=>setTimeout(resolve,3000)); if (!live()) return;
          const r = await call({action:'secretaryPoll',id:started.id}); if (!live()) return;
          if (r.pending) continue;
          showResult(r); el('Status').textContent = 'Review the sources, proposed wording and questions.';
          if (mode !== 'research') {
            try { proposal = JSON.parse(r.text.trim().replace(/^\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60$/gi,'')).fields; } catch {}
            el('Apply').hidden = !proposal || typeof proposal !== 'object' || Array.isArray(proposal);
          }
          return;
        }
        throw Error('Research timed out. Narrow the assignment and try again.');
      } catch(error) { if (live()) el('Status').textContent = error.message; }
    });
  }
  el('Apply').addEventListener('click',() => {
    if (!active() || !proposal || !confirm('Replace the open '+mode+' form with this proposal for review? Unsaved entries in that form will be cleared.')) return;
    const form = mode === 'papers' ? articleForm : blogForm;
    form.reset();
    for (const input of form.elements) {
      if (input.type === 'checkbox') { input.checked = false; continue; }
      if (!input.name || ['button','submit'].includes(input.type)) continue;
      let v = proposal[input.name];
      if (Array.isArray(v)) v = v.filter(s=>typeof s === 'string').join(', ');
      input.value = typeof v === 'string' ? v : '';
    }
    if (mode === 'papers') {
      if (el('RecordLabel').hidden || !proposal.doi) {
        form.elements.doi.value = ''; form.elements.doi_status.value = 'UNREGISTERED_DRAFT';
      }
      const authors = Array.isArray(proposal.authors) ? proposal.authors.filter(a=>a && typeof a === 'object') : [];
      setAuthors(authors.length ? authors : [{}]);
    }
    form.dispatchEvent(new Event('input',{bubbles:true})); activatePane(mode); form.scrollIntoView();
  });
};
