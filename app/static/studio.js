/* Presentation Studio client controller */
(function () {
  'use strict';

  var STORAGE_KEY = 'presentation_studio_state_v1';
  var THEME_KEY = 'presentation_studio_theme_v1';

  function applyTheme(mode) {
    var theme = mode === 'light' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', theme);
    try { localStorage.setItem(THEME_KEY, theme); } catch (e) {}
    var btn = document.getElementById('btnThemeToggle');
    if (btn) {
      var sun = btn.querySelector('.icon-sun');
      var moon = btn.querySelector('.icon-moon');
      if (sun) sun.classList.toggle('hidden', theme !== 'dark');
      if (moon) moon.classList.toggle('hidden', theme !== 'light');
      btn.setAttribute('aria-label', theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
    }
  }

  var PRESETS = {
    university: {
      university: 'Northbridge University',
      course_code: 'CS-301',
      course_title: 'Machine Learning Systems',
      faculty_name: 'Dr. Elena Vance',
      faculty_designation: 'Associate Professor',
      group_name: 'Team Horizon',
      section: 'Section A',
      topic: 'Applied Neural Signal Processing',
      subtitle: 'Filtering, classifying and interpreting EEG signals in real time',
      slide_count: 8,
      script_level: 'university',
      vocab_level: 'academic_uk',
      template_key: 'colophon',
      members: [
        { name: 'Alex Chen', id: '2026101' },
        { name: 'Priya Patel', id: '2026102' },
        { name: 'Daniel Kim', id: '2026103' }
      ]
    },
    school: {
      university: 'Oakridge High School',
      course_code: 'SCI-104',
      course_title: 'General Science',
      faculty_name: 'Ms. Hannah Brooks',
      faculty_designation: 'Science Teacher',
      group_name: 'Group B',
      section: 'Grade 10',
      topic: 'How Renewable Energy Powers Cities',
      subtitle: 'Solar panels, wind turbines and clean battery storage',
      slide_count: 6,
      script_level: 'school',
      vocab_level: 'simple',
      template_key: 'carbon_executive',
      color_overrides: {
        canvas: '#F4EFE4', panel: '#E9E1D0', ink: '#1F2421',
        primary: '#2F6F55', secondary: '#2563EB', muted: '#5A5D58',
        hairline: '#C9C0AE', bar_key: 'bar_emerald_lime'
      },
      members: [
        { name: 'Maya Lin', id: '1004' },
        { name: 'Noah Reid', id: '1008' }
      ]
    },
    pitch: {
      university: 'Meridian Labs',
      course_code: 'SEED-Q1',
      course_title: 'Product Briefing',
      faculty_name: 'Investment Committee',
      faculty_designation: 'Seed Review Panel',
      group_name: 'Core Team',
      section: 'Series Seed',
      topic: 'Automated Security Triage Platform',
      subtitle: 'Reducing alert noise across cloud engineering teams',
      slide_count: 8,
      script_level: 'real_presentation',
      vocab_level: 'standard',
      template_key: 'bento_obsidian',
      color_overrides: {},
      members: [
        { name: 'Jordan Lee', id: '' },
        { name: 'Sonia Rahman', id: '' }
      ]
    }
  };

  function cloneDefaults() {
    var p = PRESETS.university;
    return {
      preset: 'university',
      university: p.university,
      course_code: p.course_code,
      course_title: p.course_title,
      faculty_name: p.faculty_name,
      faculty_designation: p.faculty_designation,
      group_name: p.group_name,
      section: p.section,
      topic: p.topic,
      subtitle: p.subtitle,
      slide_count: p.slide_count,
      member_sort: 'manual',
      script_mode: 'generate',
      own_script: '',
      script_key_points: '',
      script_tone: 'academic',
      script_extra_instructions: '',
      aiScriptDrafted: false,
      script_level: p.script_level,
      vocab_level: p.vocab_level,
      animation: true,
      auto_generate_images: false,
      image_style: 'editorial',
      title_font: '',
      body_font: '',
      title_size_pt: 32,
      body_size_pt: 19,
      include_credits: true,
      include_references: false,
      references_text: '',
      include_qa: false,
      include_finale: true,
      finale_title: 'Thank You',
      finale_subtitle: 'Questions & academic discussion',
      embed_speaker_notes: true,
      progress_bar_style: 'auto',
      morph_duration_ms: 1100,
      show_presenter_pill: true,
      show_visual_caption: true,
      show_slide_numbers: true,
      custom_footer_text: '',
      output_prefix: '',
      total_minutes: 0,
      qa_question_count: 3,
      include_uk_pronunciation: true,
      template_key: p.template_key,
      color_overrides: {},
      custom_template: null,
      custom_logo: null,
      slide_overrides: {},
      outputs: { pptx: true, pdf: true, docx: true },
      members: p.members.map(function (m) { return { name: m.name, id: m.id }; })
    };
  }

  var state = Object.assign(cloneDefaults(), {
    templates: [],
    tplCategory: 'all',
    tplSearch: '',
    colorPresets: [],
    imageStyles: [],
    fontsList: [],
    layoutChoices: [],
    progressBarStyles: [],
    motionCatalog: {},
    slideMediaMode: 'diagram',
    lastEditorSlideNum: null,
    previewTab: 'slide',
    previewIndex: 0,
    plan: null,
    // Session memory only — never saved to localStorage or server disk
    aiProvider: 'auto',
    geminiApiKey: '',
    geminiBaseUrl: '',
    openaiApiKey: '',
    openaiBaseUrl: '',
    reviewUploadSlideNum: null
  });

  var previewTimer = null;
  var previewSeq = 0;

  function $(id) { return document.getElementById(id); }

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function showError(msg) {
    var box = $('errorBanner');
    if (!msg) { box.classList.add('hidden'); return; }
    $('errorText').textContent = msg;
    box.classList.remove('hidden');
  }

  function stripHash(hex) {
    return String(hex || 'F6F1E4').replace(/^#/, '').toUpperCase();
  }

  function motionUrl(key, tpl, anim) {
    return '/api/motion-asset/' + encodeURIComponent(key) +
      '?bg=' + encodeURIComponent(stripHash(tpl.canvas)) +
      '&panel=' + encodeURIComponent(stripHash(tpl.panel)) +
      '&ink=' + encodeURIComponent(stripHash(tpl.ink)) +
      '&primary=' + encodeURIComponent(stripHash(tpl.primary)) +
      '&secondary=' + encodeURIComponent(stripHash(tpl.secondary)) +
      '&anim=' + (anim ? '1' : '0');
  }

  function hexLuminance(hex) {
    var s = stripHash(hex);
    var r = parseInt(s.slice(0, 2), 16) / 255;
    var g = parseInt(s.slice(2, 4), 16) / 255;
    var b = parseInt(s.slice(4, 6), 16) / 255;
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }

  function layoutBadgeLabel(style) {
    var map = {
      bento: 'Bento',
      infographic_cards: 'Cards',
      wrapped: 'Wrapped',
      minimal_swiss: 'Swiss',
      editorial_zine: 'Zine',
      editorial: 'Editorial'
    };
    return map[style] || 'Editorial';
  }

  function saveDraft() {
    try {
      var payload = {
        preset: state.preset,
        university: $('universityInput').value,
        course_code: $('courseCodeInput').value,
        course_title: $('courseTitleInput').value,
        faculty_name: $('facultyNameInput').value,
        faculty_designation: $('facultyDesigInput').value,
        group_name: $('groupNameInput').value,
        section: $('sectionInput').value,
        topic: $('topicInput').value,
        subtitle: $('subtitleInput').value,
        slide_count: parseInt($('slideCountRange').value, 10) || 8,
        member_sort: state.member_sort,
        script_mode: state.script_mode,
        own_script: $('ownScriptInput').value,
        script_key_points: $('scriptKeyPointsInput') ? $('scriptKeyPointsInput').value : state.script_key_points,
        script_tone: $('scriptToneSelect') ? $('scriptToneSelect').value : state.script_tone,
        script_extra_instructions: $('scriptExtraPromptInput') ? $('scriptExtraPromptInput').value : state.script_extra_instructions,
        aiScriptDrafted: Boolean(state.aiScriptDrafted),
        script_level: state.script_level,
        vocab_level: state.vocab_level,
        animation: state.animation,
        auto_generate_images: state.auto_generate_images,
        image_style: state.image_style,
        title_font: state.title_font,
        body_font: state.body_font,
        title_size_pt: state.title_size_pt,
        body_size_pt: state.body_size_pt,
        include_credits: state.include_credits,
        include_references: state.include_references,
        references_text: $('referencesInput') ? $('referencesInput').value : state.references_text,
        include_qa: state.include_qa,
        include_finale: state.include_finale,
        finale_title: $('finaleTitleInput') ? $('finaleTitleInput').value : state.finale_title,
        finale_subtitle: $('finaleSubInput') ? $('finaleSubInput').value : state.finale_subtitle,
        embed_speaker_notes: state.embed_speaker_notes,
        progress_bar_style: state.progress_bar_style,
        morph_duration_ms: state.morph_duration_ms,
        show_presenter_pill: state.show_presenter_pill,
        show_visual_caption: state.show_visual_caption,
        show_slide_numbers: state.show_slide_numbers,
        custom_footer_text: $('customFooterInput') ? $('customFooterInput').value : state.custom_footer_text,
        output_prefix: $('outputPrefixInput') ? $('outputPrefixInput').value : state.output_prefix,
        total_minutes: state.total_minutes,
        qa_question_count: state.qa_question_count,
        include_uk_pronunciation: state.include_uk_pronunciation,
        template_key: state.template_key,
        color_overrides: state.color_overrides,
        custom_template: state.custom_template,
        custom_logo: state.custom_logo,
        slide_overrides: state.slide_overrides,
        outputs: state.outputs,
        members: state.members
      };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
    } catch (e) {}
  }

  function loadDraft() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      var saved = JSON.parse(raw);
      if (!saved || typeof saved !== 'object') return;
      if (saved.university != null) state.university = saved.university;
      if (saved.course_code != null) state.course_code = saved.course_code;
      if (saved.course_title != null) state.course_title = saved.course_title;
      if (saved.faculty_name != null) state.faculty_name = saved.faculty_name;
      if (saved.faculty_designation != null) state.faculty_designation = saved.faculty_designation;
      if (saved.group_name != null) state.group_name = saved.group_name;
      if (saved.section != null) state.section = saved.section;
      if (saved.topic != null) state.topic = saved.topic;
      if (saved.subtitle != null) state.subtitle = saved.subtitle;
      if (saved.slide_count) state.slide_count = saved.slide_count;
      if (saved.member_sort) state.member_sort = saved.member_sort;
      if (saved.script_mode) state.script_mode = saved.script_mode;
      if (saved.own_script != null) state.own_script = saved.own_script;
      if (saved.script_key_points != null) state.script_key_points = saved.script_key_points;
      if (saved.script_tone) state.script_tone = saved.script_tone;
      if (saved.script_extra_instructions != null) state.script_extra_instructions = saved.script_extra_instructions;
      if (typeof saved.aiScriptDrafted === 'boolean') state.aiScriptDrafted = saved.aiScriptDrafted;
      if (saved.script_level) state.script_level = saved.script_level;
      if (saved.vocab_level) state.vocab_level = saved.vocab_level;
      if (typeof saved.animation === 'boolean') state.animation = saved.animation;
      if (typeof saved.auto_generate_images === 'boolean') state.auto_generate_images = saved.auto_generate_images;
      if (saved.image_style) state.image_style = saved.image_style;
      ['title_font', 'body_font', 'references_text', 'finale_title', 'finale_subtitle', 'progress_bar_style', 'custom_footer_text', 'output_prefix'].forEach(function (k) {
        if (saved[k] != null) state[k] = saved[k];
      });
      ['title_size_pt', 'body_size_pt', 'morph_duration_ms', 'total_minutes', 'qa_question_count'].forEach(function (k) {
        if (saved[k] != null && !isNaN(Number(saved[k]))) state[k] = Number(saved[k]);
      });
      ['include_credits', 'include_references', 'include_qa', 'include_finale', 'embed_speaker_notes', 'show_presenter_pill', 'show_visual_caption', 'show_slide_numbers', 'include_uk_pronunciation'].forEach(function (k) {
        if (typeof saved[k] === 'boolean') state[k] = saved[k];
      });
      if (saved.template_key) state.template_key = saved.template_key;
      if (saved.color_overrides && typeof saved.color_overrides === 'object') state.color_overrides = saved.color_overrides;
      if (saved.custom_template) state.custom_template = saved.custom_template;
      if (saved.custom_logo) state.custom_logo = saved.custom_logo;
      if (saved.slide_overrides && typeof saved.slide_overrides === 'object') state.slide_overrides = saved.slide_overrides;
      if (saved.outputs && typeof saved.outputs === 'object') state.outputs = saved.outputs;
      if (Array.isArray(saved.members) && saved.members.length) state.members = saved.members;
      if (saved.preset) state.preset = saved.preset;
    } catch (e) {}
  }

  function syncInputsFromState() {
    $('universityInput').value = state.university;
    $('courseCodeInput').value = state.course_code;
    $('courseTitleInput').value = state.course_title;
    $('facultyNameInput').value = state.faculty_name;
    $('facultyDesigInput').value = state.faculty_designation;
    $('groupNameInput').value = state.group_name;
    $('sectionInput').value = state.section;
    $('topicInput').value = state.topic;
    $('subtitleInput').value = state.subtitle;
    $('slideCountRange').value = String(state.slide_count);
    $('slideCountVal').textContent = state.slide_count + ' slides';
    $('totalDeckMeta').textContent = (state.slide_count + 3) + ' deck slides';
    $('ownScriptInput').value = state.own_script;
    $('ownScriptWrap').classList.toggle('hidden', state.script_mode !== 'own');
    if ($('scriptKeyPointsInput')) $('scriptKeyPointsInput').value = state.script_key_points || '';
    if ($('scriptToneSelect')) $('scriptToneSelect').value = state.script_tone || 'academic';
    if ($('scriptExtraPromptInput')) $('scriptExtraPromptInput').value = state.script_extra_instructions || '';
    $('animSwitch').setAttribute('aria-checked', String(state.animation));
    if ($('deckImageStyle')) $('deckImageStyle').value = state.image_style || 'editorial';
    if ($('editAiStyle')) $('editAiStyle').value = state.image_style || 'editorial';
    updateAiGateBanners();
    updateReviewExportState();
    if ($('titleFontSelect')) $('titleFontSelect').value = state.title_font || '';
    if ($('bodyFontSelect')) $('bodyFontSelect').value = state.body_font || '';
    if ($('titleSizeRange')) $('titleSizeRange').value = String(state.title_size_pt || 32);
    if ($('titleSizeVal')) $('titleSizeVal').textContent = (state.title_size_pt || 32) + ' pt';
    if ($('bodySizeRange')) $('bodySizeRange').value = String(state.body_size_pt || 19);
    if ($('bodySizeVal')) $('bodySizeVal').textContent = (state.body_size_pt || 19) + ' pt';
    if ($('progressBarSelect')) $('progressBarSelect').value = state.progress_bar_style || 'auto';
    if ($('referencesInput')) $('referencesInput').value = state.references_text || '';
    if ($('referencesWrap')) $('referencesWrap').classList.toggle('hidden', !state.include_references);
    if ($('finaleTitleInput')) $('finaleTitleInput').value = state.finale_title || 'Thank You';
    if ($('finaleSubInput')) $('finaleSubInput').value = state.finale_subtitle || 'Questions & academic discussion';
    if ($('finaleTextWrap')) $('finaleTextWrap').classList.toggle('hidden', !state.include_finale);
    if ($('customFooterInput')) $('customFooterInput').value = state.custom_footer_text || '';
    if ($('outputPrefixInput')) $('outputPrefixInput').value = state.output_prefix || '';
    if ($('totalMinutesRange')) $('totalMinutesRange').value = String(state.total_minutes || 0);
    if ($('totalMinutesVal')) $('totalMinutesVal').textContent = state.total_minutes > 0 ? state.total_minutes + ' min' : 'Auto pace';
    if ($('chkUkPronun')) $('chkUkPronun').setAttribute('aria-checked', String(Boolean(state.include_uk_pronunciation)));
    document.querySelectorAll('.ui-check[data-struct]').forEach(function (chk) {
      chk.setAttribute('aria-checked', String(Boolean(state[chk.getAttribute('data-struct')])));
    });
    document.querySelectorAll('.ui-check[data-chrome]').forEach(function (chk) {
      chk.setAttribute('aria-checked', String(Boolean(state[chk.getAttribute('data-chrome')])));
    });
    setSegActive($('segMorphSpeed'), 'data-speed', String(state.morph_duration_ms || 1100));
    setSegActive($('segQaCount'), 'data-qacount', String(state.qa_question_count == null ? 3 : state.qa_question_count));
    updateDrawerBadges();

    setSegActive($('segPreset'), 'data-preset', state.preset);
    setSegActive($('segSort'), 'data-value', state.member_sort);
    setSegActive($('segScriptMode'), 'data-value', state.script_mode);
    setSegActive($('segScriptLevel'), 'data-value', state.script_level);
    setSegActive($('segVocabLevel'), 'data-value', state.vocab_level);

    document.querySelectorAll('.ui-check[data-format]').forEach(function (chk) {
      var fmt = chk.getAttribute('data-format');
      chk.setAttribute('aria-checked', String(Boolean(state.outputs[fmt])));
    });

    if (state.custom_logo && state.custom_logo.url) {
      $('customLogoThumb').src = state.custom_logo.url;
      $('customLogoLabel').textContent = state.custom_logo.filename || 'Logo';
      $('customLogoPill').classList.remove('hidden');
    } else {
      $('customLogoPill').classList.add('hidden');
    }

    if (state.custom_template && state.custom_template.filename) {
      $('customTplLabel').textContent = state.custom_template.filename + ' (' + (state.custom_template.slide_count || '?') + ' pages)';
      $('customTplPill').classList.remove('hidden');
    } else {
      $('customTplPill').classList.add('hidden');
    }
  }

  function setSegActive(group, attr, val) {
    if (!group) return;
    var activeBtn = null;
    group.querySelectorAll('button').forEach(function (b) {
      var active = b.getAttribute(attr) === val;
      b.setAttribute('aria-pressed', String(active));
      if (active) activeBtn = b;
    });
    if (activeBtn && group.classList.contains('ui-segmented')) {
      group.style.setProperty('--ui-seg-x', activeBtn.offsetLeft + 'px');
      group.style.setProperty('--ui-seg-w', activeBtn.offsetWidth + 'px');
    }
  }

  function collectConfig() {
    var outs = Object.keys(state.outputs).filter(function (k) { return state.outputs[k]; });
    var cfg = {
      university: $('universityInput').value.trim(),
      course_code: $('courseCodeInput').value.trim(),
      course_title: $('courseTitleInput').value.trim(),
      faculty_name: $('facultyNameInput').value.trim(),
      faculty_designation: $('facultyDesigInput').value.trim(),
      group_name: $('groupNameInput').value.trim(),
      section: $('sectionInput').value.trim(),
      members: state.members.slice(),
      member_sort: state.member_sort,
      topic: $('topicInput').value.trim(),
      subtitle: $('subtitleInput').value.trim(),
      slide_count: parseInt($('slideCountRange').value, 10) || 8,
      script_mode: state.script_mode,
      own_script: $('ownScriptInput').value,
      script_key_points: $('scriptKeyPointsInput') ? $('scriptKeyPointsInput').value.trim() : (state.script_key_points || ''),
      script_tone: $('scriptToneSelect') ? $('scriptToneSelect').value : (state.script_tone || 'academic'),
      script_extra_instructions: $('scriptExtraPromptInput') ? $('scriptExtraPromptInput').value.trim() : (state.script_extra_instructions || ''),
      script_level: state.script_level,
      vocab_level: state.vocab_level,
      animation: state.animation,
      auto_generate_images: state.auto_generate_images,
      image_style: state.image_style || 'editorial',
      title_font: state.title_font || '',
      body_font: state.body_font || '',
      title_size_pt: parseInt(state.title_size_pt, 10) || 32,
      body_size_pt: parseInt(state.body_size_pt, 10) || 19,
      include_credits: Boolean(state.include_credits),
      include_references: Boolean(state.include_references),
      references_text: $('referencesInput') ? $('referencesInput').value : (state.references_text || ''),
      include_qa: Boolean(state.include_qa),
      include_finale: Boolean(state.include_finale),
      finale_title: $('finaleTitleInput') ? $('finaleTitleInput').value.trim() : (state.finale_title || 'Thank You'),
      finale_subtitle: $('finaleSubInput') ? $('finaleSubInput').value.trim() : (state.finale_subtitle || 'Questions & academic discussion'),
      embed_speaker_notes: Boolean(state.embed_speaker_notes),
      progress_bar_style: state.progress_bar_style || 'auto',
      morph_duration_ms: parseInt(state.morph_duration_ms, 10) || 1100,
      show_presenter_pill: Boolean(state.show_presenter_pill),
      show_visual_caption: Boolean(state.show_visual_caption),
      show_slide_numbers: Boolean(state.show_slide_numbers),
      custom_footer_text: $('customFooterInput') ? $('customFooterInput').value.trim() : (state.custom_footer_text || ''),
      output_prefix: $('outputPrefixInput') ? $('outputPrefixInput').value.trim() : (state.output_prefix || ''),
      total_minutes: parseInt(state.total_minutes, 10) || 0,
      qa_question_count: state.qa_question_count == null ? 3 : parseInt(state.qa_question_count, 10),
      include_uk_pronunciation: Boolean(state.include_uk_pronunciation),
      template_key: state.template_key,
      color_overrides: state.color_overrides,
      custom_template: state.custom_template,
      custom_logo: state.custom_logo,
      slide_overrides: state.slide_overrides,
      outputs: outs
    };
    if (state.aiProvider && state.aiProvider !== 'auto') {
      cfg.ai_provider = state.aiProvider;
    }
    if (state.geminiApiKey) {
      cfg.gemini_api_key = state.geminiApiKey;
    }
    if (state.geminiBaseUrl) {
      cfg.gemini_base_url = state.geminiBaseUrl;
    }
    if (state.openaiApiKey) {
      cfg.openai_api_key = state.openaiApiKey;
    }
    if (state.openaiBaseUrl) {
      cfg.openai_base_url = state.openaiBaseUrl;
    }
    return cfg;
  }

  function renderMembers() {
    var list = $('memberList');
    list.innerHTML = '';
    $('memberCountLabel').textContent = state.members.length + (state.members.length === 1 ? ' member' : ' members');

    state.members.forEach(function (m, idx) {
      var row = document.createElement('div');
      row.className = 'member-row';

      var nameIn = document.createElement('input');
      nameIn.className = 'input ui-focus';
      nameIn.type = 'text';
      nameIn.value = m.name;
      nameIn.placeholder = 'Name';
      nameIn.setAttribute('aria-label', 'Member ' + (idx + 1) + ' name');
      nameIn.addEventListener('input', function () {
        state.members[idx].name = nameIn.value;
        schedulePreview();
      });

      var idIn = document.createElement('input');
      idIn.className = 'input mono ui-focus';
      idIn.type = 'text';
      idIn.value = m.id;
      idIn.placeholder = 'ID (optional)';
      idIn.setAttribute('aria-label', 'Member ' + (idx + 1) + ' ID');
      idIn.addEventListener('input', function () {
        state.members[idx].id = idIn.value;
        schedulePreview();
      });

      var actions = document.createElement('div');
      actions.className = 'member-actions';

      actions.appendChild(makeIconBtn('Move up', '<polyline points="18 15 12 9 6 15"></polyline>', idx === 0, function () {
        var tmp = state.members[idx - 1];
        state.members[idx - 1] = state.members[idx];
        state.members[idx] = tmp;
        renderMembers();
        schedulePreview();
      }));
      actions.appendChild(makeIconBtn('Move down', '<polyline points="6 9 12 15 18 9"></polyline>', idx === state.members.length - 1, function () {
        var tmp = state.members[idx + 1];
        state.members[idx + 1] = state.members[idx];
        state.members[idx] = tmp;
        renderMembers();
        schedulePreview();
      }));
      actions.appendChild(makeIconBtn('Remove member', '<line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line>', state.members.length <= 1, function () {
        state.members.splice(idx, 1);
        renderMembers();
        schedulePreview();
      }, true));

      row.appendChild(nameIn);
      row.appendChild(idIn);
      row.appendChild(actions);
      list.appendChild(row);
    });
  }

  function makeIconBtn(label, svgInner, disabled, onClick, isDanger) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'btn-icon ui-press ui-focus' + (isDanger ? ' danger' : '');
    b.disabled = disabled;
    b.setAttribute('aria-label', label);
    b.innerHTML = '<svg class="icon" viewBox="0 0 24 24">' + svgInner + '</svg>';
    b.addEventListener('click', onClick);
    return b;
  }

  function updateDrawerBadges() {
    var totalExtras = (state.include_credits ? 1 : 0) + (state.include_references ? 1 : 0) + (state.include_qa ? 1 : 0) + (state.include_finale ? 1 : 0);
    if ($('totalDeckMeta')) $('totalDeckMeta').textContent = (state.slide_count + 1 + totalExtras) + ' deck slides';
    if ($('structureMetaBadge')) {
      var names = [];
      if (state.include_credits) names.push('Credits');
      if (state.include_references) names.push('Refs');
      if (state.include_qa) names.push('Q&A');
      if (state.include_finale) names.push('Finale');
      $('structureMetaBadge').textContent = names.length ? names.join(' + ') : 'Content only';
    }
    if ($('typoMetaBadge')) {
      var fn = state.title_font || 'Auto';
      $('typoMetaBadge').textContent = fn + ' · ' + (state.title_size_pt || 32) + '/' + (state.body_size_pt || 19) + 'pt';
    }
    if ($('chromeMetaBadge')) {
      var barTxt = state.progress_bar_style === 'none' ? 'No bar' : (state.progress_bar_style === 'solid' ? 'Solid' : 'Neon');
      $('chromeMetaBadge').textContent = barTxt + ' · ' + ((state.morph_duration_ms || 1100) / 1000).toFixed(1) + 's';
    }
    if ($('exportMetaBadge')) {
      var tm = state.total_minutes > 0 ? state.total_minutes + 'm' : 'Auto';
      $('exportMetaBadge').textContent = tm + (state.include_uk_pronunciation ? ' · UK tips' : '');
    }
  }

  function populateCustomizationSelects() {
    ['titleFontSelect', 'bodyFontSelect'].forEach(function (id) {
      var sel = $(id);
      if (!sel || !state.fontsList.length) return;
      sel.innerHTML = '<option value="">Template default</option>';
      state.fontsList.forEach(function (f) {
        var opt = document.createElement('option');
        opt.value = f;
        opt.textContent = f;
        sel.appendChild(opt);
      });
    });
    if ($('titleFontSelect')) $('titleFontSelect').value = state.title_font || '';
    if ($('bodyFontSelect')) $('bodyFontSelect').value = state.body_font || '';

    var barSel = $('progressBarSelect');
    if (barSel && state.progressBarStyles.length) {
      barSel.innerHTML = '';
      state.progressBarStyles.forEach(function (p) {
        var opt = document.createElement('option');
        opt.value = p.key;
        opt.textContent = p.name;
        barSel.appendChild(opt);
      });
      barSel.value = state.progress_bar_style || 'auto';
    }

    var laySel = $('editSlideLayout');
    if (laySel && state.layoutChoices.length) {
      laySel.innerHTML = '';
      state.layoutChoices.forEach(function (c) {
        var opt = document.createElement('option');
        opt.value = c.key;
        opt.textContent = c.name;
        laySel.appendChild(opt);
      });
    }
  }

  function populatePresenterSelect() {
    var sel = $('editSlidePresenter');
    if (!sel) return;
    sel.innerHTML = '<option value="">Auto-assigned</option>';
    (state.members || []).forEach(function (m) {
      if (!m || !m.name) return;
      var opt = document.createElement('option');
      opt.value = m.name;
      opt.textContent = m.name + (m.id ? ' (' + m.id + ')' : '');
      sel.appendChild(opt);
    });
  }

  function currentDeckEntry() {
    var plan = state.plan;
    if (!plan) return { kind: 'cover' };
    var seq = plan.deck_sequence;
    if (Array.isArray(seq) && seq[state.previewIndex]) return seq[state.previewIndex];
    if (state.previewIndex === 0) return { kind: 'cover' };
    if (state.previewIndex === 1) return { kind: 'credits' };
    if (state.previewIndex === plan.total_deck_slides - 1) return { kind: 'finale' };
    return { kind: 'content', content_idx: state.previewIndex - 2 };
  }

  function ensureSlideOverride(sl) {
    var k = String(sl.num);
    if (!state.slide_overrides[k]) {
      state.slide_overrides[k] = {
        title: sl.title,
        bullets: (sl.bullets || []).slice(),
        motion_key: sl.motion_key,
        spoken: sl.spoken || '',
        custom_image: sl.custom_image || null,
        layout_override: sl.layout_override || '',
        presenter_override: sl.presenter_override || ''
      };
    }
  }

  function swapSlideOverrides(numA, numB) {
    var kA = String(numA), kB = String(numB);
    var ov = Object.assign({}, state.slide_overrides);
    var tmpA = ov[kA];
    var tmpB = ov[kB];
    if (tmpB !== undefined) ov[kA] = tmpB; else delete ov[kA];
    if (tmpA !== undefined) ov[kB] = tmpA; else delete ov[kB];
    state.slide_overrides = ov;
  }

  function emptyVisualPlaceholderHtml(tpl, compact) {
    var title = compact ? 'No visual yet' : 'No visual selected yet';
    var sub = compact
      ? 'Copy prompt, upload, or fill free icons'
      : 'Use Fill free icons, Photos, Upload, or AI in Review all';
    var styleStr = tpl
      ? ' style="background:' + esc(tpl.panel || 'var(--bg-well)') + ';border-color:' + esc(tpl.hairline || 'var(--border)') + ';color:' + esc(tpl.muted || 'var(--text-muted)') + ';"'
      : '';
    return (
      '<div class="visual-empty-placeholder' + (compact ? ' is-compact' : '') + '"' + styleStr + '>' +
        '<div class="visual-empty-title"' + (tpl && tpl.ink ? ' style="color:' + esc(tpl.ink) + ';"' : '') + '>' + esc(title) + '</div>' +
        '<div class="visual-empty-sub">' + esc(sub) + '</div>' +
      '</div>'
    );
  }

  function populateDiagramSelect() {
    var sel = $('editSlideDiagram');
    sel.innerHTML = '';
    var noneOpt = document.createElement('option');
    noneOpt.value = '';
    noneOpt.textContent = 'None (clean icon plate on export)';
    sel.appendChild(noneOpt);
    Object.keys(state.motionCatalog).forEach(function (k) {
      var item = state.motionCatalog[k];
      if (item.category !== 'Domain Diagram') return;
      var opt = document.createElement('option');
      opt.value = k;
      opt.textContent = k.replace(/_/g, ' ') + ' — ' + item.courses;
      sel.appendChild(opt);
    });
  }

  function populateImageStyleSelects() {
    if (!state.imageStyles.length) return;
    ['deckImageStyle', 'editAiStyle'].forEach(function (id) {
      var sel = $(id);
      if (!sel) return;
      sel.innerHTML = '';
      state.imageStyles.forEach(function (s) {
        var opt = document.createElement('option');
        opt.value = s.key;
        opt.textContent = s.name;
        sel.appendChild(opt);
      });
      sel.value = state.image_style || 'editorial';
    });
  }

  function showSlideImgStatus(msg, kind) {
    var el = $('slideImgStatus');
    if (!el) return;
    if (!msg) {
      el.textContent = '';
      el.className = 'slide-img-status hidden';
      return;
    }
    el.textContent = msg;
    el.className = 'slide-img-status' + (kind === 'ok' ? ' is-ok' : (kind === 'err' ? ' is-err' : ''));
  }

  function sourceLabel(src) {
    var map = {
      gemini: 'Gemini AI',
      openai: 'ChatGPT (OpenAI)',
      pollinations: 'Cloud AI (Pollinations)',
      wikimedia: 'Wikimedia Commons',
      icon: 'Vector icon plate',
      upload: 'Uploaded image'
    };
    return map[src] || 'Custom image';
  }

  function aiStatusText() {
    var hasG = Boolean(state.geminiApiKey);
    var hasO = Boolean(state.openaiApiKey);
    if (hasG && hasO) return 'Gemini + ChatGPT';
    if (hasG) return 'Gemini active';
    if (hasO) return 'ChatGPT active';
    return 'AI connect';
  }

  function updateAiButtonUi() {
    var lbl = $('aiKeyBtnLabel');
    var dot = $('aiKeyDot');
    var connected = Boolean(state.geminiApiKey || state.openaiApiKey);
    if (lbl) lbl.textContent = aiStatusText();
    if (dot) dot.classList.toggle('hidden', !connected);
  }

  function hasAiKey() {
    return Boolean(state.geminiApiKey || state.openaiApiKey);
  }

  function updateAiGateBanners() {
    var connected = hasAiKey();
    var scriptBanner = $('aiScriptGateBanner');
    var scriptBox = $('aiScriptDetailsBox');
    var visualBanner = $('aiVisualGateBanner');
    if (scriptBanner) {
      scriptBanner.classList.toggle('hidden', connected || state.script_mode !== 'generate');
    }
    if (scriptBox) {
      scriptBox.classList.toggle('hidden', state.script_mode !== 'generate');
    }
    if (visualBanner) {
      visualBanner.classList.toggle('hidden', connected);
    }
  }

  function openAiKeyPopover() {
    var pop = $('aiKeyPopover');
    var keyBtn = $('btnAiKey');
    if (!pop || !keyBtn) return;
    pop.classList.remove('hidden');
    keyBtn.setAttribute('aria-expanded', 'true');
    requestAnimationFrame(function () {
      setSegActive($('segAiProvider'), 'data-provider', state.aiProvider || 'auto');
    });
    if ($('geminiKeyInput')) $('geminiKeyInput').focus();
  }

  function switchPreviewTab(tabName) {
    state.previewTab = tabName || 'slide';
    $('slideStageWell').classList.toggle('hidden', state.previewTab !== 'slide');
    $('slideEditorBox').classList.toggle('hidden', state.previewTab !== 'edit');
    $('scriptPreviewBox').classList.toggle('hidden', state.previewTab !== 'script');
    if ($('reviewAllBox')) $('reviewAllBox').classList.toggle('hidden', state.previewTab !== 'review');
    var seg = $('segPreviewTab');
    if (seg) {
      seg.querySelectorAll('button[role="tab"]').forEach(function (btn) {
        var active = btn.getAttribute('data-tab') === state.previewTab;
        btn.setAttribute('aria-selected', String(active));
      });
    }
    if (state.previewTab === 'edit') {
      renderEditor();
      requestAnimationFrame(function () {
        setSegActive($('segSlideMediaMode'), 'data-mode', state.slideMediaMode);
      });
    } else if (state.previewTab === 'review') {
      renderReviewAll();
    }
    updateReviewExportState();
  }

  function refreshAiHint() {
    var aiHint = $('slideAiHint');
    updateAiGateBanners();
    if (!aiHint) return;
    var hasG = Boolean(state.geminiApiKey);
    var hasO = Boolean(state.openaiApiKey);
    if (hasG && hasO) {
      var first = state.aiProvider === 'openai' ? 'ChatGPT (OpenAI)' : 'Gemini AI';
      aiHint.textContent = 'Ready: ' + first + ' primary with automatic backup provider.';
    } else if (hasG) {
      aiHint.textContent = 'Ready: Gemini AI (Nano Banana) generates slide illustrations.';
    } else if (hasO) {
      aiHint.textContent = 'Ready: ChatGPT (OpenAI) generates slide illustrations.';
    } else {
      aiHint.textContent = 'Connect Gemini or ChatGPT in AI connect to generate AI images, or switch to Upload or Icons.';
    }
  }

  var iconSearchTimer = null;

  function setSlideMediaMode(mode) {
    state.slideMediaMode = mode || 'diagram';
    $('mediaPanelDiagram').classList.toggle('hidden', state.slideMediaMode !== 'diagram');
    $('mediaPanelAi').classList.toggle('hidden', state.slideMediaMode !== 'ai');
    $('mediaPanelSearch').classList.toggle('hidden', state.slideMediaMode !== 'search');
    if ($('mediaPanelIcon')) $('mediaPanelIcon').classList.toggle('hidden', state.slideMediaMode !== 'icon');
    $('mediaPanelUpload').classList.toggle('hidden', state.slideMediaMode !== 'upload');
    setSegActive($('segSlideMediaMode'), 'data-mode', state.slideMediaMode);
    if (state.slideMediaMode === 'icon' && $('iconResultsGrid') && !$('iconResultsGrid').children.length) {
      handleSearchIcons($('editIconQuery') ? $('editIconQuery').value : '');
    }
  }

  function handleSearchIcons(query) {
    var grid = $('iconResultsGrid');
    if (!grid) return Promise.resolve([]);
    return fetch('/api/search-icons?limit=24&q=' + encodeURIComponent(String(query || '').trim()))
      .then(function (r) { return r.json(); })
      .then(function (data) {
        var icons = data.icons || [];
        grid.innerHTML = '';
        if (!icons.length) {
          showSlideImgStatus('No matching icons found. Try a broader word like brain, chart or shield.', '');
          return icons;
        }
        icons.forEach(function (ic) {
          var tile = document.createElement('button');
          tile.type = 'button';
          tile.className = 'icon-tile ui-focus';
          tile.title = ic.label;
          tile.innerHTML =
            '<img src="' + esc(ic.url) + '" alt="' + esc(ic.label) + '" decoding="sync">' +
            '<span class="icon-tile-label">' + esc(ic.name) + '</span>';
          tile.addEventListener('click', function () {
            var cols = activeColors();
            var labelTxt = ($('editSlideTitle') && $('editSlideTitle').value.trim()) ? $('editSlideTitle').value.trim().slice(0, 48) : ic.label;
            showSlideImgStatus('Rendering palette-matched icon plate...', '');
            fetch('/api/render-icon', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                icon_name: ic.name,
                label: labelTxt,
                canvas: cols.canvas,
                panel: cols.panel,
                primary: cols.primary,
                secondary: cols.secondary
              })
            })
              .then(function (rr) { return rr.json().then(function (rd) { return { ok: rr.ok, data: rd }; }); })
              .then(function (res) {
                if (!res.ok) {
                  showSlideImgStatus(res.data.error || 'Could not render icon', 'err');
                  return;
                }
                setSlideCustomImage(res.data.image);
                showSlideImgStatus('Applied ' + ic.label + ' icon plate to this slide.', 'ok');
              })
              .catch(function () { showSlideImgStatus('Could not render icon plate.', 'err'); });
          });
          grid.appendChild(tile);
        });
        return icons;
      })
      .catch(function () { return []; });
  }

  function showDocStatus(msg, kind) {
    var el = $('docImportStatus');
    if (!el) return;
    if (!msg) {
      el.textContent = '';
      el.className = 'slide-img-status hidden';
      return;
    }
    el.textContent = msg;
    el.className = 'slide-img-status' + (kind === 'ok' ? ' is-ok' : (kind === 'err' ? ' is-err' : ''));
  }

  function handleDocumentImport(file) {
    if (!file) return;
    showDocStatus('Extracting headings and points from ' + file.name + '...', '');
    var fd = new FormData();
    fd.append('file', file);
    fd.append('slide_count', String(parseInt($('slideCountRange').value, 10) || 8));
    fetch('/api/import-document', { method: 'POST', body: fd })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok) {
          showDocStatus(res.data.error || 'Could not import document', 'err');
          return;
        }
        var doc = res.data.document;
        if (doc.topic) $('topicInput').value = doc.topic;
        $('ownScriptInput').value = doc.own_script || '';
        state.script_mode = 'own';
        state.slide_count = doc.slide_count || state.slide_count;
        state.slide_overrides = {};
        $('slideCountRange').value = String(state.slide_count);
        $('slideCountVal').textContent = state.slide_count + ' slides';
        $('ownScriptWrap').classList.remove('hidden');
        setSegActive($('segScriptMode'), 'data-value', 'own');
        updateDrawerBadges();
        showDocStatus('Imported ' + doc.filename + ' (' + doc.word_count + ' words → ' + doc.slide_count + ' slides).', 'ok');
        schedulePreview();
      })
      .catch(function () { showDocStatus('Document import failed.', 'err'); });
  }

  function handleDraftAiSlides() {
    var statusEl = $('aiDraftStatus');
    function _setDraftMsg(txt, err) {
      if (!statusEl) return;
      if (!txt) { statusEl.classList.add('hidden'); return; }
      statusEl.textContent = txt;
      statusEl.style.color = err ? 'var(--status-err)' : 'var(--text-secondary)';
      statusEl.classList.remove('hidden');
    }
    if (!hasAiKey()) {
      _setDraftMsg('Connect your Gemini or ChatGPT API key in AI connect first.', true);
      openAiKeyPopover();
      return Promise.reject(new Error('AI key required'));
    }
    var cfg = collectConfig();
    var scriptInline = { box: 'scriptProgressBox', label: 'scriptGenLabel', pct: 'scriptGenPct', bar: 'scriptGenBar' };
    var scriptSteps = [
      { key: 'brief', label: 'Brief' },
      { key: 'connect', label: 'AI model' },
      { key: 'draft', label: 'Draft slides' },
      { key: 'review', label: 'Review ready' }
    ];
    _setDraftMsg('Generating tailored slides and spoken script with AI...', false);
    startTaskProgress(
      'Generating AI script',
      scriptSteps,
      'Preparing topic brief and slide structure...',
      (cfg.topic || 'Presentation') + ' · ' + (cfg.slide_count || 8) + ' content slides',
      scriptInline
    );
    setGenProgressUi(16, 'connect', 'Sending prompt to AI model...', 'Waiting for structured JSON slides');
    var stageTimers = [
      setTimeout(function () {
        if (genActiveInline === scriptInline && genDisplayedPct < 88) {
          setGenProgressUi(42, 'draft', 'Drafting slide headings and bullets...', 'Applying British English & direct voice rules');
        }
      }, 1100),
      setTimeout(function () {
        if (genActiveInline === scriptInline && genDisplayedPct < 88) {
          setGenProgressUi(68, 'draft', 'Writing natural spoken scripts...', 'Structuring presenter cues and takeaways');
        }
      }, 3200),
      setTimeout(function () {
        if (genActiveInline === scriptInline && genDisplayedPct < 92) {
          setGenProgressUi(84, 'review', 'Finalising slide JSON for review...', 'Almost ready to inspect on stage');
        }
      }, 6500)
    ];
    function _clearStageTimers() {
      stageTimers.forEach(function (t) { clearTimeout(t); });
    }

    return fetch('/api/draft-ai-slides', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(cfg)
    })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        _clearStageTimers();
        if (!res.ok) {
          finishTaskProgress(false, '', '', scriptInline);
          _setDraftMsg(res.data.error || 'AI script generation failed.', true);
          throw new Error(res.data.error || 'AI script generation failed');
        }
        var slides = res.data.slides || [];
        var nextOv = {};
        slides.forEach(function (sl) {
          var prev = (state.slide_overrides && state.slide_overrides[String(sl.num)]) || {};
          nextOv[String(sl.num)] = {
            title: sl.title,
            bullets: sl.bullets || [],
            motion_key: sl.motion_key || prev.motion_key || '',
            spoken: sl.spoken || '',
            custom_image: prev.custom_image || null,
            layout_override: prev.layout_override || '',
            presenter_override: prev.presenter_override || ''
          };
        });
        state.slide_overrides = nextOv;
        if (slides.length >= 2 && slides.length !== state.slide_count) {
          state.slide_count = slides.length;
          if ($('slideCountRange')) $('slideCountRange').value = String(slides.length);
          if ($('slideCountVal')) $('slideCountVal').textContent = slides.length + ' slides';
        }
        state.aiScriptDrafted = true;
        var srcName = res.data.provider_label || (res.data.provider === 'openai' ? 'ChatGPT (OpenAI)' : 'Gemini AI');
        _setDraftMsg('Drafted ' + slides.length + ' slides with ' + srcName + '. Review every slide on the right.', false);
        saveDraft();
        return finishTaskProgress(
          true,
          'Drafted ' + slides.length + ' slides with ' + srcName,
          'Opening Review all workspace...',
          scriptInline
        ).then(function () {
          return fetchPreview().then(function () {
            switchPreviewTab('review');
          });
        });
      })
      .catch(function (err) {
        _clearStageTimers();
        finishTaskProgress(false, '', '', scriptInline);
        if (err && err.message) _setDraftMsg(err.message, true);
        throw err;
      });
  }

  function handleGenerateAllImages() {
    var statusEl = $('deckImgGenStatus');
    function _setImgMsg(txt, err) {
      if (!statusEl) return;
      if (!txt) { statusEl.classList.add('hidden'); return; }
      statusEl.textContent = txt;
      statusEl.style.color = err ? 'var(--status-err)' : 'var(--text-secondary)';
      statusEl.classList.remove('hidden');
    }
    if (!hasAiKey()) {
      _setImgMsg('Connect Gemini or ChatGPT in AI connect first, or upload images in Review all.', true);
      openAiKeyPopover();
      return Promise.reject(new Error('AI key required'));
    }
    var cfg = collectConfig();
    cfg.overwrite_existing = false;
    var imgInline = { box: 'imgGenProgressBox', label: 'imgGenLabel', pct: 'imgGenPct', bar: 'imgGenBar' };
    var imgSteps = [
      { key: 'plan', label: 'Slide plan' },
      { key: 'visuals', label: 'AI images' },
      { key: 'review', label: 'Review ready' }
    ];
    _setImgMsg('Starting AI image generation for slides without custom visuals...', false);
    startTaskProgress(
      'Generating AI slide visuals',
      imgSteps,
      'Starting AI image generation...',
      cfg.topic || 'Preparing slide prompts',
      imgInline
    );

    return fetch('/api/generate-deck-images-stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(cfg)
    })
      .then(function (res) {
        if (!res.ok) {
          return res.json().catch(function () { return {}; }).then(function (d) {
            throw new Error(d.error || ('Image generation failed (HTTP ' + res.status + ')'));
          });
        }
        var finalResult = null;
        function handleLine(line) {
          var t = String(line || '').trim();
          if (!t) return;
          var evt = null;
          try { evt = JSON.parse(t); } catch (e) { return; }
          if (evt.type === 'progress') {
            _setImgMsg(evt.label + (evt.detail ? ' — ' + evt.detail : ''), false);
            setGenProgressUi(evt.pct || 0, evt.stage || 'visuals', evt.label || 'Generating AI slide images...', evt.detail || '');
          } else if (evt.type === 'error') {
            throw new Error(evt.error || 'Image generation failed');
          } else if (evt.type === 'result') {
            finalResult = evt.data;
          }
        }
        if (!res.body || !res.body.getReader) {
          return res.text().then(function (txt) {
            txt.split('\n').forEach(handleLine);
            if (!finalResult) throw new Error('Stream ended unexpectedly');
            return finalResult;
          });
        }
        var reader = res.body.getReader();
        var decoder = new TextDecoder('utf-8');
        var buf = '';
        function pump() {
          return reader.read().then(function (chunk) {
            if (chunk.done) {
              if (buf.trim()) handleLine(buf);
              if (!finalResult) throw new Error('Stream ended before completion');
              return finalResult;
            }
            buf += decoder.decode(chunk.value, { stream: true });
            var lines = buf.split('\n');
            buf = lines.pop() || '';
            lines.forEach(handleLine);
            return pump();
          });
        }
        return pump();
      })
      .then(function (data) {
        var imgs = data.images || {};
        var plan = state.plan;
        Object.keys(imgs).forEach(function (numKey) {
          var sl = plan ? (plan.slides || []).find(function (s) { return String(s.num) === numKey; }) : null;
          var prev = state.slide_overrides[numKey] ? Object.assign({}, state.slide_overrides[numKey]) : (sl ? {
            title: sl.title,
            bullets: (sl.bullets || []).slice(),
            motion_key: sl.motion_key || '',
            spoken: sl.spoken || '',
            layout_override: sl.layout_override || '',
            presenter_override: sl.presenter_override || ''
          } : {});
          prev.custom_image = imgs[numKey];
          state.slide_overrides[numKey] = prev;
        });
        var failList = data.failed || [];
        var failN = failList.length;
        var summary = 'Generated ' + (data.generated || 0) + ' of ' + (data.requested || 0) + ' AI slide images.';
        if (failN) {
          var firstErr = (failList[0] && failList[0].error) ? failList[0].error : 'Provider rejected the request.';
          summary += ' ' + failN + ' slide(s) failed: ' + firstErr;
        }
        _setImgMsg(summary, failN > 0 && (data.generated || 0) === 0);
        if (failN > 0 && (data.generated || 0) === 0) {
          showError(summary);
          finishTaskProgress(false, '', '', imgInline);
          saveDraft();
          return fetchPreview().then(function () {
            switchPreviewTab('review');
          });
        }
        saveDraft();
        return finishTaskProgress(true, summary, 'Opening Review all workspace...', imgInline).then(function () {
          return fetchPreview().then(function () {
            switchPreviewTab('review');
          });
        });
      })
      .catch(function (err) {
        finishTaskProgress(false, '', '', imgInline);
        _setImgMsg((err && err.message) ? err.message : 'Image generation failed.', true);
        throw err;
      });
  }

  function handleFillFreeIcons() {
    var statusEl = $('deckImgGenStatus');
    function _setImgMsg(txt, err) {
      if (!statusEl) return;
      if (!txt) { statusEl.classList.add('hidden'); return; }
      statusEl.textContent = txt;
      statusEl.style.color = err ? 'var(--status-err)' : 'var(--text-secondary)';
      statusEl.classList.remove('hidden');
    }
    var cfg = collectConfig();
    _setImgMsg('Generating free palette-matched vector icon visuals...', false);
    aiTaskBusy = true;
    updateReviewExportState();
    return fetch('/api/fill-free-icons', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(cfg)
    })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        aiTaskBusy = false;
        if (!res.ok) {
          updateReviewExportState();
          _setImgMsg(res.data.error || 'Could not generate free icon visuals.', true);
          throw new Error(res.data.error || 'Icon fill failed');
        }
        var imgs = res.data.images || {};
        var plan = state.plan;
        Object.keys(imgs).forEach(function (numKey) {
          var sl = plan ? (plan.slides || []).find(function (s) { return String(s.num) === numKey; }) : null;
          var prev = state.slide_overrides[numKey] ? Object.assign({}, state.slide_overrides[numKey]) : (sl ? {
            title: sl.title,
            bullets: (sl.bullets || []).slice(),
            motion_key: sl.motion_key || '',
            spoken: sl.spoken || '',
            layout_override: sl.layout_override || '',
            presenter_override: sl.presenter_override || ''
          } : {});
          prev.custom_image = imgs[numKey];
          state.slide_overrides[numKey] = prev;
        });
        _setImgMsg('Applied ' + (res.data.generated || 0) + ' free offline vector icon visuals. Review all slides on the right.', false);
        showError('');
        saveDraft();
        updateReviewExportState();
        return fetchPreview().then(function () {
          switchPreviewTab('review');
        });
      })
      .catch(function (err) {
        aiTaskBusy = false;
        updateReviewExportState();
        throw err;
      });
  }

  var reviewPreviewTimer = null;

  function ensureOverrideForSlide(sl) {
    var key = String(sl.num);
    if (!state.slide_overrides[key]) {
      state.slide_overrides[key] = {
        title: sl.title,
        bullets: (sl.bullets || []).slice(),
        motion_key: sl.motion_key || '',
        spoken: sl.spoken || '',
        custom_image: sl.custom_image || null,
        layout_override: sl.layout_override || '',
        presenter_override: sl.presenter_override || ''
      };
    }
    return state.slide_overrides[key];
  }

  function updateReviewSummary() {
    var plan = state.plan;
    if (!plan) return;
    var slides = plan.slides || [];
    var customCount = slides.filter(function (s) { return Boolean(s.custom_image && s.custom_image.url); }).length;
    var sPill = $('reviewScriptPill');
    var vPill = $('reviewVisualsPill');
    if (sPill) {
      var hasOv = Object.keys(state.slide_overrides || {}).length > 0;
      if (state.script_mode === 'own') {
        sPill.textContent = 'Script: own notes';
        sPill.classList.add('is-ok');
      } else if (state.aiScriptDrafted) {
        sPill.textContent = 'Script: AI ready to review';
        sPill.classList.add('is-ok');
      } else if (hasOv) {
        sPill.textContent = 'Script: edited';
        sPill.classList.add('is-ok');
      } else {
        sPill.textContent = 'Script: not drafted yet';
        sPill.classList.remove('is-ok');
      }
    }
    if (vPill) {
      vPill.textContent = customCount + ' / ' + slides.length + ' custom visuals';
      vPill.classList.toggle('is-ok', slides.length > 0 && customCount === slides.length);
    }
    updateReviewExportState();
  }

  function updateReviewExportState() {
    var btn = $('btnGenerateFromReview');
    var needsScript = (
      state.script_mode === 'generate' &&
      !state.aiScriptDrafted &&
      Object.keys(state.slide_overrides || {}).length === 0
    );
    if (btn) {
      var locked = Boolean(aiTaskBusy || genBusy || needsScript);
      btn.disabled = locked;
      if (aiTaskBusy) {
        btn.title = 'Wait for AI generation to finish before exporting';
      } else if (genBusy) {
        btn.title = 'Presentation build in progress';
      } else if (needsScript) {
        btn.title = 'Generate your script first (Step 1) or switch to Use own script';
      } else {
        btn.title = 'Export your reviewed slides to PPTX, PDF and Word';
      }
    }
    if ($('btnDraftAiSlides')) $('btnDraftAiSlides').disabled = Boolean(aiTaskBusy || genBusy);
    if ($('btnGenerateAllImages')) $('btnGenerateAllImages').disabled = Boolean(aiTaskBusy || genBusy);
    if ($('btnFillFreeIcons')) $('btnFillFreeIcons').disabled = Boolean(aiTaskBusy || genBusy);
  }

  function renderReviewAll() {
    var list = $('reviewSlideList');
    var plan = state.plan;
    if (!list || !plan) return;
    updateReviewSummary();
    var tpl = plan.template || {};
    var slides = plan.slides || [];
    list.innerHTML = '';

    slides.forEach(function (sl, idx) {
      var card = document.createElement('article');
      card.className = 'review-slide-card';
      card.setAttribute('data-slide-num', String(sl.num));

      var hasImg = Boolean(sl.custom_image && sl.custom_image.url);
      var hasDiagram = !hasImg && Boolean(sl.motion_key);
      var srcTxt = hasImg ? sourceLabel(sl.custom_image.source) : (hasDiagram ? 'Built-in diagram' : 'No visual yet');
      var thumbInner = hasImg
        ? '<img src="' + esc(sl.custom_image.url) + '" alt="Slide ' + esc(sl.num) + ' visual">'
        : (hasDiagram
          ? '<img src="' + esc(motionUrl(sl.motion_key, tpl, false)) + '" alt="Slide ' + esc(sl.num) + ' visual">'
          : emptyVisualPlaceholderHtml(null, true));

      card.innerHTML =
        '<div class="review-card-head">' +
          '<span class="review-card-num">Slide ' + esc(sl.num) + ' · ' + esc(sl.section || 'Content') + '</span>' +
          '<div class="review-card-meta">' +
            '<span>' + esc(sl.presenter_name || '') + '</span>' +
            '<span class="review-src-badge' + (hasImg ? ' is-custom' : '') + '">' + esc(srcTxt) + '</span>' +
          '</div>' +
        '</div>' +
        '<div class="review-card-grid">' +
          '<div class="review-fields-col">' +
            '<input class="input ui-focus review-title-input" type="text" value="' + esc(sl.title || '') + '" placeholder="Slide heading" aria-label="Slide ' + esc(sl.num) + ' title">' +
            '<textarea class="textarea ui-focus review-bullets-input" style="min-height:68px;" placeholder="One bullet per line" aria-label="Slide ' + esc(sl.num) + ' bullets">' + esc((sl.bullets || []).join('\n')) + '</textarea>' +
            '<textarea class="textarea ui-focus review-spoken-input" style="min-height:68px;" placeholder="Spoken script for this slide" aria-label="Slide ' + esc(sl.num) + ' spoken script">' + esc(sl.spoken || '') + '</textarea>' +
          '</div>' +
          '<div class="review-visual-col">' +
            '<div class="review-thumb-box">' + thumbInner + '</div>' +
            '<div class="review-card-actions">' +
              '<button type="button" class="btn btn-secondary ui-press ui-focus review-regen-btn">Regenerate AI</button>' +
              '<button type="button" class="btn btn-secondary ui-press ui-focus review-copy-btn" title="Copy image prompt for free Gemini or ChatGPT web chat">Copy prompt</button>' +
              '<button type="button" class="btn btn-secondary ui-press ui-focus review-upload-btn">Upload image</button>' +
              '<button type="button" class="btn btn-ghost ui-press ui-focus review-open-btn">Open in editor</button>' +
            '</div>' +
            '<div class="review-card-status" role="status" aria-live="polite"></div>' +
          '</div>' +
        '</div>';

      var titleIn = card.querySelector('.review-title-input');
      var bulletsIn = card.querySelector('.review-bullets-input');
      var spokenIn = card.querySelector('.review-spoken-input');
      var statusEl = card.querySelector('.review-card-status');
      var thumbBox = card.querySelector('.review-thumb-box');
      var badgeEl = card.querySelector('.review-src-badge');

      function _syncText() {
        var ov = ensureOverrideForSlide(sl);
        ov.title = titleIn.value;
        ov.bullets = bulletsIn.value.split(/\r?\n/).map(function (b) { return b.trim(); }).filter(Boolean);
        ov.spoken = spokenIn.value;
        sl.title = ov.title;
        sl.bullets = ov.bullets.slice();
        sl.spoken = ov.spoken;
        saveDraft();
        updateReviewSummary();
        clearTimeout(reviewPreviewTimer);
        reviewPreviewTimer = setTimeout(function () {
          renderStage();
          renderEditor();
        }, 180);
      }

      titleIn.addEventListener('input', _syncText);
      bulletsIn.addEventListener('input', _syncText);
      spokenIn.addEventListener('input', _syncText);

      card.querySelector('.review-regen-btn').addEventListener('click', function () {
        if (!hasAiKey()) {
          statusEl.textContent = 'Connect Gemini or ChatGPT in AI connect first.';
          statusEl.className = 'review-card-status is-err';
          openAiKeyPopover();
          return;
        }
        var btn = this;
        btn.disabled = true;
        statusEl.textContent = 'Generating AI visual...';
        statusEl.className = 'review-card-status';
        var cols = activeColors();
        var bulletsHint = (sl.bullets || []).slice(0, 2).join(', ');
        var pTxt = (state.topic || '') + ': ' + (titleIn.value || sl.title || '') + (bulletsHint ? ' — ' + bulletsHint : '');
        var payload = {
          prompt: pTxt,
          style: state.image_style || 'editorial',
          canvas: cols.canvas,
          primary: cols.primary,
          ai_provider: state.aiProvider || 'auto'
        };
        if (state.geminiApiKey) payload.gemini_api_key = state.geminiApiKey;
        if (state.geminiBaseUrl) payload.gemini_base_url = state.geminiBaseUrl;
        if (state.openaiApiKey) payload.openai_api_key = state.openaiApiKey;
        if (state.openaiBaseUrl) payload.openai_base_url = state.openaiBaseUrl;
        fetch('/api/generate-image', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        })
          .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
          .then(function (res) {
            btn.disabled = false;
            if (!res.ok) {
              statusEl.textContent = res.data.error || 'Generation failed.';
              statusEl.className = 'review-card-status is-err';
              return;
            }
            var ov = ensureOverrideForSlide(sl);
            ov.custom_image = res.data.image;
            sl.custom_image = res.data.image;
            if (thumbBox) thumbBox.innerHTML = '<img src="' + esc(res.data.image.url) + '" alt="Slide ' + esc(sl.num) + ' visual">';
            badgeEl.textContent = sourceLabel(res.data.image.source);
            badgeEl.classList.add('is-custom');
            statusEl.textContent = 'Updated with ' + sourceLabel(res.data.image.source) + '.';
            statusEl.className = 'review-card-status is-ok';
            saveDraft();
            updateReviewSummary();
            renderStage();
          })
          .catch(function () {
            btn.disabled = false;
            statusEl.textContent = 'Could not reach image generator.';
            statusEl.className = 'review-card-status is-err';
          });
      });

      var copyBtn = card.querySelector('.review-copy-btn');
      if (copyBtn) {
        copyBtn.addEventListener('click', function () {
          var bulletsTxt = (sl.bullets || []).slice(0, 3).join('; ');
          var styleLabel = state.image_style || 'editorial';
          var promptStr = (
            'Create a clean 16:9 ' + styleLabel + ' presentation visual (no text, no watermarks) for: ' +
            (state.topic || '') + ' — ' + (titleIn.value || sl.title || '') +
            (bulletsTxt ? '. Key concepts: ' + bulletsTxt : '') + '.'
          );
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(promptStr).then(function () {
              statusEl.textContent = 'Copied prompt — paste in gemini.google.com or chatgpt.com, then click Upload image.';
              statusEl.className = 'review-card-status is-ok';
            }).catch(function () {
              statusEl.textContent = promptStr;
              statusEl.className = 'review-card-status';
            });
          } else {
            statusEl.textContent = promptStr;
            statusEl.className = 'review-card-status';
          }
        });
      }

      card.querySelector('.review-upload-btn').addEventListener('click', function () {
        state.reviewUploadSlideNum = sl.num;
        var inp = $('reviewUploadInput');
        if (inp) {
          inp.value = '';
          inp.click();
        }
      });

      card.querySelector('.review-open-btn').addEventListener('click', function () {
        var seq = plan.deck_sequence || [];
        var deckIdx = seq.findIndex(function (e) { return e.kind === 'content' && e.content_idx === idx; });
        if (deckIdx >= 0) state.previewIndex = deckIdx;
        renderStage();
        switchPreviewTab('edit');
      });

      list.appendChild(card);
    });
  }

  function setSlideCustomImage(imgMeta) {
    var plan = state.plan;
    if (!plan) return;
    var entry = currentDeckEntry();
    if (entry.kind !== 'content') return;
    var sl = plan.slides[entry.content_idx];
    if (!sl) return;
    var key = String(sl.num);
    var prev = state.slide_overrides[key] ? Object.assign({}, state.slide_overrides[key]) : {
      title: sl.title,
      bullets: sl.bullets.slice(),
      motion_key: sl.motion_key,
      spoken: sl.spoken,
      layout_override: sl.layout_override || '',
      presenter_override: sl.presenter_override || ''
    };
    prev.custom_image = imgMeta || null;
    state.slide_overrides[key] = prev;
    sl.custom_image = imgMeta || null;

    var badge = $('editorOverrideBadge');
    badge.textContent = 'Edited';
    badge.classList.add('is-edited');
    $('btnResetSlide').disabled = false;

    saveDraft();
    renderStage();
    renderEditor();
  }

  var COLOR_ROLES = ['canvas', 'panel', 'ink', 'primary', 'secondary', 'muted', 'hairline'];
  var HEX_RE = /^#?[0-9A-Fa-f]{6}$/;

  function activeColors() {
    var base = null;
    if (state.plan && state.plan.template) base = state.plan.template;
    else {
      base = state.templates.filter(function (t) { return t.key === state.template_key; })[0] || state.templates[0] || {};
    }
    var out = {};
    COLOR_ROLES.forEach(function (r) {
      out[r] = String((state.color_overrides && state.color_overrides[r]) || base[r] || '#FFFFFF').toUpperCase();
      if (out[r].charAt(0) !== '#') out[r] = '#' + out[r];
    });
    return out;
  }

  function syncColorPickers() {
    var cols = activeColors();
    COLOR_ROLES.forEach(function (role) {
      var val = cols[role];
      var picker = document.querySelector('[data-color-role="' + role + '"]');
      var hexIn = document.querySelector('[data-hex-role="' + role + '"]');
      if (picker && document.activeElement !== picker) picker.value = val;
      if (hexIn && document.activeElement !== hexIn) hexIn.value = val;
    });
    document.querySelectorAll('.color-preset-chip').forEach(function (chip) {
      var k = chip.getAttribute('data-preset-key');
      var pr = state.colorPresets.filter(function (x) { return x.key === k; })[0];
      var match = pr && pr.canvas.toUpperCase() === cols.canvas && pr.primary.toUpperCase() === cols.primary && pr.secondary.toUpperCase() === cols.secondary;
      chip.setAttribute('aria-pressed', String(Boolean(match)));
    });
  }

  function applyColorChange(role, hexVal) {
    var cleaned = String(hexVal || '').trim().replace(/^#/, '');
    if (!/^[0-9A-Fa-f]{6}$/.test(cleaned)) return;
    var norm = '#' + cleaned.toUpperCase();
    state.color_overrides = Object.assign({}, state.color_overrides);
    state.color_overrides[role] = norm;
    if (state.plan && state.plan.template) {
      state.plan.template[role] = norm;
    }
    syncColorPickers();
    renderStage();
    schedulePreview();
  }

  function renderColorPresets() {
    var grid = $('colorPresetGrid');
    if (!grid) return;
    grid.innerHTML = '';
    state.colorPresets.forEach(function (p) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'color-preset-chip ui-press ui-focus';
      btn.setAttribute('data-preset-key', p.key);
      btn.setAttribute('aria-pressed', 'false');
      btn.title = p.name;
      btn.innerHTML =
        '<span class="preset-dots">' +
          '<span class="preset-dot" style="background:' + esc(p.canvas) + ';"></span>' +
          '<span class="preset-dot" style="background:' + esc(p.primary) + ';"></span>' +
          '<span class="preset-dot" style="background:' + esc(p.secondary) + ';"></span>' +
        '</span>' +
        '<span class="preset-chip-name">' + esc(p.name) + '</span>';
      btn.addEventListener('click', function () {
        var ov = { bar_key: p.bar_key };
        COLOR_ROLES.forEach(function (r) { ov[r] = p[r]; });
        state.color_overrides = ov;
        if (state.plan && state.plan.template) {
          COLOR_ROLES.forEach(function (r) { state.plan.template[r] = p[r]; });
          state.plan.template.bar_key = p.bar_key;
        }
        syncColorPickers();
        renderStage();
        schedulePreview();
      });
      grid.appendChild(btn);
    });
    syncColorPickers();
  }

  function renderTemplateGrid() {
    var grid = $('templateGrid');
    grid.innerHTML = '';
    var cat = state.tplCategory || 'all';
    var q = String(state.tplSearch || '').trim().toLowerCase();
    var filtered = state.templates.filter(function (t) {
      if (cat !== 'all' && (t.category || 'core') !== cat) return false;
      if (!q) return true;
      var hay = (t.name + ' ' + t.description + ' ' + (t.category || '') + ' ' + (t.layout_style || '')).toLowerCase();
      return hay.indexOf(q) !== -1;
    });
    if ($('tplTotalCount')) {
      $('tplTotalCount').textContent = (cat === 'all' && !q)
        ? String(state.templates.length)
        : (filtered.length + ' / ' + state.templates.length);
    }
    if (!filtered.length) {
      var empty = document.createElement('div');
      empty.className = 'tpl-empty-note';
      empty.textContent = 'No templates match your filter. Try clearing search or selecting All.';
      grid.appendChild(empty);
      return;
    }
    filtered.forEach(function (t) {
      var st = t.layout_style || 'editorial';
      var thumbInner = '';
      if (st === 'bento') {
        thumbInner =
          '<div class="thumb-arch-bento">' +
            '<div class="tb-hero" style="background:' + esc(t.panel) + ';border-color:' + esc(t.hairline) + ';border-left:2px solid ' + esc(t.primary) + ';"></div>' +
            '<div class="tb-side" style="background:' + esc(t.panel) + ';border-color:' + esc(t.hairline) + ';"></div>' +
            '<div class="tb-foot" style="background:' + esc(t.panel) + ';border-color:' + esc(t.hairline) + ';"></div>' +
            '<div class="tb-foot" style="background:' + esc(t.panel) + ';border-color:' + esc(t.hairline) + ';"></div>' +
          '</div>';
      } else if (st === 'infographic_cards') {
        thumbInner =
          '<div class="thumb-arch-sidebar">' +
            '<div class="ts-left" style="background:' + esc(t.panel) + ';border-top:3px solid ' + esc(t.primary) + ';border-right:1px solid ' + esc(t.hairline) + ';"></div>' +
            '<div class="ts-right">' +
              '<div class="tpl-thumb-title" style="background:' + esc(t.primary) + ';"></div>' +
              '<div class="ts-kpis"><span style="background:' + esc(t.panel) + ';border-top:2px solid ' + esc(t.primary) + ';"></span><span style="background:' + esc(t.panel) + ';border-top:2px solid ' + esc(t.secondary) + ';"></span><span style="background:' + esc(t.panel) + ';border-top:2px solid ' + esc(t.primary) + ';"></span></div>' +
            '</div>' +
          '</div>';
      } else if (st === 'wrapped') {
        thumbInner =
          '<div class="thumb-arch-wrapped">' +
            '<div class="tw-spine" style="background:' + esc(t.primary) + ';"></div>' +
            '<div class="tw-main">' +
              '<div class="tw-pill" style="background:' + esc(t.primary) + ';"></div>' +
              '<div class="tpl-thumb-title" style="background:' + esc(t.primary) + ';width:66%;"></div>' +
              '<div class="tw-bar" style="background:' + esc(t.panel) + ';border-top:1px solid ' + esc(t.primary) + ';"></div>' +
            '</div>' +
            '<div class="tw-num" style="color:' + esc(t.panel) + ';">01</div>' +
          '</div>';
      } else if (st === 'minimal_swiss') {
        thumbInner =
          '<div class="thumb-arch-swiss">' +
            '<div class="tsw-left" style="border-right:1px solid ' + esc(t.hairline) + ';"><span style="background:' + esc(t.muted) + ';"></span><span style="background:' + esc(t.muted) + ';"></span></div>' +
            '<div class="tsw-right"><div class="tsw-sq" style="background:' + esc(t.primary) + ';"></div><div class="tpl-thumb-title" style="background:' + esc(t.primary) + ';width:80%;"></div></div>' +
          '</div>';
      } else if (st === 'editorial_zine') {
        thumbInner =
          '<div class="thumb-arch-zine" style="border:1px solid ' + esc(t.hairline) + ';border-left:3px solid ' + esc(t.secondary) + ';">' +
            '<div class="tpl-thumb-title" style="background:' + esc(t.primary) + ';margin:auto;width:62%;"></div>' +
            '<div class="tz-ribbon" style="background:' + esc(t.panel) + ';border-top:1px solid ' + esc(t.secondary) + ';"></div>' +
          '</div>';
      } else {
        thumbInner =
          '<div class="tpl-thumb-bar" style="background:' + esc(t.primary) + ';"></div>' +
          '<div class="tpl-thumb-title" style="background:' + esc(t.primary) + ';"></div>' +
          '<div class="tpl-thumb-lines">' +
            '<div class="tpl-thumb-line" style="width:82%;background:' + esc(t.secondary) + ';"></div>' +
            '<div class="tpl-thumb-line" style="width:58%;background:' + esc(t.muted) + ';"></div>' +
          '</div>';
      }

      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'tpl-card ui-press ui-press--surface ui-focus';
      btn.setAttribute('aria-pressed', String(state.template_key === t.key));
      btn.innerHTML =
        '<div class="tpl-thumb" style="background:' + esc(t.canvas) + ';border-color:' + esc(t.hairline) + ';">' +
          thumbInner +
        '</div>' +
        '<div>' +
          '<div class="tpl-meta-row">' +
            '<span class="tpl-name">' + esc(t.name) + '</span>' +
            '<span class="tpl-layout-tag">' + esc(layoutBadgeLabel(st)) + '</span>' +
          '</div>' +
          '<div class="tpl-desc">' + esc(t.description) + '</div>' +
        '</div>';
      btn.addEventListener('click', function () {
        state.template_key = t.key;
        state.color_overrides = {};
        renderTemplateGrid();
        fetchPreview().then(syncColorPickers);
      });
      grid.appendChild(btn);
    });
  }

  function schedulePreview() {
    var sc = parseInt($('slideCountRange').value, 10) || 8;
    state.slide_count = sc;
    $('slideCountVal').textContent = sc + ' slides';
    updateDrawerBadges();
    saveDraft();
    clearTimeout(previewTimer);
    previewTimer = setTimeout(fetchPreview, 140);
  }

  function fetchPreview() {
    var cfg = collectConfig();
    cfg.auto_generate_images = false; // Keep live preview instant; auto-generate runs on export
    cfg.preview_only = true;          // Never trigger paid AI script APIs on live typing
    var mySeq = ++previewSeq;
    return fetch('/api/preview-plan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(cfg)
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (mySeq !== previewSeq) return; // Discard stale out-of-order response
        if (data.error) { showError(data.error); return; }
        state.plan = data.plan;
        if (state.previewIndex >= state.plan.total_deck_slides) {
          state.previewIndex = state.plan.total_deck_slides - 1;
        }
        renderStage();
        renderEditor();
        if (state.previewTab === 'review') renderReviewAll();
        else updateReviewSummary();
        syncColorPickers();
      })
      .catch(function () {});
  }

  function renderEditor() {
    var plan = state.plan;
    if (!plan) return;
    var entry = currentDeckEntry();
    var isContent = entry.kind === 'content';

    $('editorEmptyState').classList.toggle('hidden', isContent);
    $('editorFieldsWrap').classList.toggle('hidden', !isContent);
    if (!isContent) {
      var firstC = (plan.deck_sequence || []).findIndex(function (e) { return e.kind === 'content'; });
      if ($('btnJumpContentSlide')) {
        $('btnJumpContentSlide').textContent = 'Jump to Slide ' + (firstC >= 0 ? firstC + 1 : 2);
      }
      return;
    }

    var sl = plan.slides[entry.content_idx];
    if (!sl) return;
    var key = String(sl.num);
    var hasOverride = Boolean(state.slide_overrides && state.slide_overrides[key]);

    populatePresenterSelect();
    $('editorSlideLabel').textContent = 'Content slide ' + sl.num + ' (' + sl.presenter_name + ')';
    var badge = $('editorOverrideBadge');
    badge.textContent = hasOverride ? 'Edited' : 'Default';
    badge.classList.toggle('is-edited', hasOverride);
    $('btnResetSlide').disabled = !hasOverride;
    if ($('btnAddSlide')) $('btnAddSlide').disabled = plan.slide_count >= 24;
    if ($('btnDupSlide')) $('btnDupSlide').disabled = plan.slide_count >= 24;
    if ($('btnDeleteSlide')) $('btnDeleteSlide').disabled = plan.slide_count <= 2;
    if ($('btnMoveSlideUp')) $('btnMoveSlideUp').disabled = sl.num <= 1;
    if ($('btnMoveSlideDown')) $('btnMoveSlideDown').disabled = sl.num >= plan.slide_count;

    // Avoid overwriting cursor while user types in the active field
    if (document.activeElement !== $('editSlideTitle')) $('editSlideTitle').value = sl.title;
    if (document.activeElement !== $('editSlideBullets')) $('editSlideBullets').value = sl.bullets.join('\n');
    if (document.activeElement !== $('editSlideDiagram')) $('editSlideDiagram').value = sl.motion_key || '';
    if (document.activeElement !== $('editSlideSpoken')) $('editSlideSpoken').value = sl.spoken;
    if ($('editSlideLayout') && document.activeElement !== $('editSlideLayout')) $('editSlideLayout').value = sl.layout_override || '';
    if ($('editSlidePresenter') && document.activeElement !== $('editSlidePresenter')) $('editSlidePresenter').value = sl.presenter_override || '';

    if (state.lastEditorSlideNum !== sl.num) {
      state.lastEditorSlideNum = sl.num;
      $('editAiPrompt').value = sl.title + ' — ' + (plan.topic || '');
      $('editWikiQuery').value = sl.title;
      $('wikiResultsGrid').innerHTML = '';
      showSlideImgStatus('', '');
    }

    var pill = $('slideCustomImgPill');
    if (sl.custom_image && sl.custom_image.url) {
      $('slideCustomImgThumb').src = sl.custom_image.url;
      $('slideCustomImgLabel').textContent = sl.custom_image.caption || sl.custom_image.filename || 'Custom visual';
      $('slideCustomImgSrc').textContent = sourceLabel(sl.custom_image.source);
      pill.classList.remove('hidden');
    } else {
      pill.classList.add('hidden');
    }

    refreshAiHint();
  }

  function applyEditorChange() {
    var plan = state.plan;
    if (!plan) return;
    var entry = currentDeckEntry();
    if (entry.kind !== 'content') return;
    var sl = plan.slides[entry.content_idx];
    if (!sl) return;
    var key = String(sl.num);

    var title = $('editSlideTitle').value;
    var bullets = $('editSlideBullets').value.split('\n').map(function (b) { return b.trim(); }).filter(Boolean);
    var diagram = $('editSlideDiagram').value;
    var spoken = $('editSlideSpoken').value;
    var layOv = $('editSlideLayout') ? $('editSlideLayout').value : '';
    var presOv = $('editSlidePresenter') ? $('editSlidePresenter').value : '';
    var prevImg = (state.slide_overrides[key] && state.slide_overrides[key].custom_image) || sl.custom_image || null;

    state.slide_overrides[key] = {
      title: title,
      bullets: bullets,
      motion_key: diagram,
      spoken: spoken,
      custom_image: prevImg,
      layout_override: layOv,
      presenter_override: presOv
    };

    // Immediate local reflect on Slide Stage + Script tab
    if (title.trim()) sl.title = title.trim();
    if (bullets.length) sl.bullets = bullets;
    sl.motion_key = diagram || '';
    sl.spoken = spoken;
    sl.layout_override = layOv;
    sl.presenter_override = presOv;
    if (presOv) {
      var matchM = (state.members || []).filter(function (m) { return m.name === presOv; })[0];
      sl.presenter_name = presOv;
      sl.presenter_id = matchM ? (matchM.id || '') : '';
      $('editorSlideLabel').textContent = 'Content slide ' + sl.num + ' (' + sl.presenter_name + ')';
    }

    var badge = $('editorOverrideBadge');
    badge.textContent = 'Edited';
    badge.classList.add('is-edited');
    $('btnResetSlide').disabled = false;

    saveDraft();
    renderStage();
  }

  function renderStage() {
    var plan = state.plan;
    if (!plan) return;

    var tpl = plan.template;
    var total = plan.total_deck_slides;
    var idx = state.previewIndex;

    $('slideCounter').textContent = (idx + 1) + ' / ' + total;
    $('topbarTplName').textContent = tpl.name;
    $('topbarTplDot').style.backgroundColor = tpl.primary;
    $('rulerAnimLabel').textContent = plan.animation ? 'Animation on' : 'Static mode';
    $('animMetaText').textContent = plan.animation ? 'Morph + GIFs' : 'Static PNGs';

    $('rulerSwatches').innerHTML =
      '<span class="swatch-chip" title="Canvas" style="background:' + esc(tpl.canvas) + ';"></span>' +
      '<span class="swatch-chip" title="Primary" style="background:' + esc(tpl.primary) + ';"></span>' +
      '<span class="swatch-chip" title="Secondary" style="background:' + esc(tpl.secondary) + ';"></span>';

    var canvas = $('slideCanvas');
    canvas.style.backgroundColor = tpl.canvas;
    canvas.style.color = tpl.ink;
    canvas.setAttribute('data-layout', tpl.layout_style || 'editorial');

    var pct = Math.max(8, Math.round(((idx + 1) / total) * 100));
    var barStyle = plan.progress_bar_style || 'auto';
    var barKey = (barStyle !== 'auto' && barStyle !== 'solid' && barStyle !== 'none' && state.motionCatalog[barStyle]) ? barStyle : tpl.bar_key;
    var barSrc = '/assets/motion_kit/' + (state.motionCatalog[barKey] ? state.motionCatalog[barKey].filename : 'bar_cobalt_cyan.gif');
    var barHtml = '';
    if (barStyle !== 'none') {
      barHtml = (plan.animation && barStyle !== 'solid')
        ? '<img class="slide-progress-fill" src="' + barSrc + '" alt="" style="width:' + pct + '%;">'
        : '<div class="slide-progress-fill" style="width:' + pct + '%;background:' + esc(tpl.primary) + ';"></div>';
    }
    var trackHtml = barStyle === 'none' ? '' : ('<div class="slide-progress-track" style="background:' + esc(tpl.panel) + ';">' + barHtml + '</div>');
    var showNums = plan.show_slide_numbers !== false;
    var showPill = plan.show_presenter_pill !== false;
    var footerLabel = plan.custom_footer_text || plan.topic;
    var numStr = showNums ? ('<span class="mono">' + String(idx + 1).padStart(2, '0') + ' / ' + String(total).padStart(2, '0') + '</span>') : '';
    var titleFontCss = '"' + String(tpl.title_font || 'Cambria').replace(/"/g, '') + '", Georgia, serif';
    var bodyFontCss = '"' + String(tpl.body_font || 'Arial').replace(/"/g, '') + '", system-ui, sans-serif';
    canvas.style.setProperty('--font-slide', titleFontCss);
    canvas.style.setProperty('--title-scale', String((plan.title_size_pt || 32) / 32));
    canvas.style.setProperty('--body-scale', String((plan.body_size_pt || 19) / 19));
    canvas.style.fontFamily = bodyFontCss;

    var customBgUrl = null;
    if (plan.custom_template && plan.custom_template.kind === 'pdf') {
      var bgFile = (idx === 0 || idx === total - 1) ? plan.custom_template.cover_bg : plan.custom_template.content_bg;
      if (bgFile) {
        var base = bgFile.split(/[\\/]/).pop();
        customBgUrl = '/uploads-rendered/' + encodeURIComponent(base);
      }
    }
    canvas.style.backgroundImage = customBgUrl ? 'url("' + customBgUrl + '")' : 'none';

    var logoUrl = plan.custom_logo && plan.custom_logo.url ? plan.custom_logo.url : null;
    var wordText = '';
    var scriptLabel = 'Slide ' + (idx + 1);
    var scriptPresenter = plan.group_name;
    var scriptContent = '';

    var entry = currentDeckEntry();
    var kind = entry.kind || 'cover';
    var style = tpl.layout_style || 'editorial';
    var priInk = hexLuminance(tpl.primary) > 0.52 ? '#111214' : '#FFFFFF';
    var secInk = hexLuminance(tpl.secondary) > 0.52 ? '#111214' : '#FFFFFF';

    if (kind === 'cover') {
      wordText = plan.topic + ' ' + plan.subtitle + ' ' + plan.university;
      scriptLabel = 'Cover slide';
      scriptPresenter = plan.assignments[0] ? plan.assignments[0].name : plan.group_name;
      scriptContent = 'Open with a brief greeting, introduce ' + plan.group_name + ' from ' + plan.university + ', and state your topic: ' + plan.topic + '.';
      var coverBrand = logoUrl
        ? '<img src="' + esc(logoUrl) + '" alt="Organization logo" style="height:26px;width:auto;max-width:110px;object-fit:contain;">'
        : '<span class="slide-eyebrow" style="color:' + esc(tpl.primary) + ';">' + esc(plan.university) + '</span>';

      if (style === 'bento') {
        canvas.innerHTML =
          trackHtml +
          '<div class="cover-bento">' +
            '<div class="cb-hero" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';border-left:4px solid ' + esc(tpl.primary) + ';">' +
              coverBrand +
              '<h3 class="slide-title" style="font-size:clamp(18px,2.1vw,28px);color:' + esc(tpl.primary) + ';margin:0;">' + esc(plan.topic) + '</h3>' +
              '<div style="font-size:clamp(10px,0.95vw,13px);color:' + esc(tpl.muted) + ';">' + esc(plan.subtitle) + '</div>' +
            '</div>' +
            '<div class="cb-stat" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';">' +
              '<span class="slide-eyebrow" style="color:' + esc(tpl.secondary) + ';">Course brief</span>' +
              '<div class="mono" style="font-size:clamp(16px,1.7vw,24px);font-weight:700;color:' + esc(tpl.ink) + ';">' + esc(plan.course_code) + '</div>' +
              '<div style="font-size:10px;color:' + esc(tpl.muted) + ';">' + esc(plan.course_title) + '</div>' +
              '<div style="height:1px;background:' + esc(tpl.hairline) + ';margin:6px 0;"></div>' +
              '<div style="font-size:clamp(12px,1.2vw,16px);font-weight:600;color:' + esc(tpl.primary) + ';">' + plan.slide_count + ' slides</div>' +
              '<div style="font-size:10px;color:' + esc(tpl.muted) + ';">' + plan.assignments.length + ' presenters · ' + esc(plan.section) + '</div>' +
            '</div>' +
            '<div class="cb-pill" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';">' +
              '<span class="slide-eyebrow" style="color:' + esc(tpl.muted) + ';">Organization and team</span>' +
              '<div style="font-size:11px;font-weight:600;color:' + esc(tpl.ink) + ';">' + esc(plan.university) + ' · ' + esc(plan.group_name) + '</div>' +
            '</div>' +
            '<div class="cb-pill" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';">' +
              '<span class="slide-eyebrow" style="color:' + esc(tpl.muted) + ';">Reviewed by</span>' +
              '<div style="font-size:11px;font-weight:600;color:' + esc(tpl.secondary) + ';">' + esc(plan.faculty_name) + ' · ' + esc(plan.faculty_designation) + '</div>' +
            '</div>' +
          '</div>';
      } else if (style === 'infographic_cards') {
        canvas.innerHTML =
          '<div class="cover-sidebar">' +
            '<div class="cs-left" style="background:' + esc(tpl.panel) + ';border-top:6px solid ' + esc(tpl.primary) + ';border-right:1px solid ' + esc(tpl.hairline) + ';">' +
              '<div>' + coverBrand + '</div>' +
              '<div class="cs-meta-block">' +
                '<span class="slide-eyebrow" style="color:' + esc(tpl.muted) + ';">Course</span>' +
                '<div class="mono" style="font-size:14px;font-weight:700;color:' + esc(tpl.ink) + ';">' + esc(plan.course_code) + '</div>' +
                '<div style="font-size:10px;color:' + esc(tpl.muted) + ';">' + esc(plan.course_title) + '</div>' +
              '</div>' +
              '<div class="cs-meta-block" style="border-top:1px solid ' + esc(tpl.hairline) + ';padding-top:8px;">' +
                '<span class="slide-eyebrow" style="color:' + esc(tpl.muted) + ';">Faculty</span>' +
                '<div style="font-size:11px;font-weight:600;color:' + esc(tpl.ink) + ';">' + esc(plan.faculty_name) + '</div>' +
                '<div style="font-size:10px;color:' + esc(tpl.secondary) + ';">' + esc(plan.faculty_designation) + '</div>' +
              '</div>' +
              '<div style="font-size:10px;font-weight:600;color:' + esc(tpl.muted) + ';">' + esc(plan.group_name) + ' · ' + esc(plan.section) + '</div>' +
            '</div>' +
            '<div class="cs-right">' +
              (barStyle === 'none' ? '' : ('<div class="slide-progress-track" style="position:relative;top:0;left:0;right:0;background:' + esc(tpl.panel) + ';">' + barHtml + '</div>')) +
              '<div style="margin:auto 0;">' +
                '<h3 class="slide-title" style="font-size:clamp(19px,2.2vw,28px);color:' + esc(tpl.primary) + ';">' + esc(plan.topic) + '</h3>' +
                '<div style="font-size:clamp(10px,1vw,13px);color:' + esc(tpl.secondary) + ';margin-top:6px;">' + esc(plan.subtitle) + '</div>' +
              '</div>' +
              '<div class="cs-kpi-row">' +
                '<div class="cs-kpi" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';border-top:3px solid ' + esc(tpl.primary) + ';"><strong class="mono" style="color:' + esc(tpl.ink) + ';">' + String(plan.slide_count).padStart(2, '0') + '</strong><span>Content slides</span></div>' +
                '<div class="cs-kpi" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';border-top:3px solid ' + esc(tpl.secondary) + ';"><strong class="mono" style="color:' + esc(tpl.ink) + ';">' + String(plan.assignments.length).padStart(2, '0') + '</strong><span>Presenters</span></div>' +
                '<div class="cs-kpi" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';border-top:3px solid ' + esc(tpl.primary) + ';"><strong style="color:' + esc(tpl.ink) + ';">' + esc(plan.section) + '</strong><span>Track</span></div>' +
              '</div>' +
            '</div>' +
          '</div>';
      } else if (style === 'wrapped') {
        canvas.innerHTML =
          '<div class="cover-wrapped">' +
            '<div class="cw-spine" style="background:' + esc(tpl.primary) + ';"></div>' +
            '<div class="cw-body">' +
              '<div class="cw-giant-num" style="color:' + esc(tpl.panel) + ';">01</div>' +
              '<div class="cw-top">' +
                '<span class="cw-pill mono" style="background:' + esc(tpl.primary) + ';color:' + priInk + ';">' + esc(plan.group_name) + ' · ' + esc(plan.course_code) + '</span>' +
                '<h3 class="slide-title" style="font-size:clamp(20px,2.4vw,31px);color:' + esc(tpl.primary) + ';margin:10px 0 6px;">' + esc(plan.topic) + '</h3>' +
                '<div style="font-size:clamp(11px,1.1vw,14px);color:' + esc(tpl.secondary) + ';max-width:80%;">' + esc(plan.subtitle) + '</div>' +
              '</div>' +
              '<div class="cw-bottom" style="background:' + esc(tpl.panel) + ';border-top:2px solid ' + esc(tpl.primary) + ';color:' + esc(tpl.ink) + ';">' +
                '<span>' + esc(plan.university) + ' · ' + esc(plan.faculty_name) + '</span>' +
                numStr +
              '</div>' +
            '</div>' +
          '</div>';
      } else if (style === 'minimal_swiss') {
        canvas.innerHTML =
          '<div class="cover-swiss">' +
            '<div class="csw-left" style="border-right:1px solid ' + esc(tpl.hairline) + ';">' +
              '<div style="margin-bottom:auto;">' + coverBrand + '</div>' +
              '<div class="csw-row" style="border-top:1px solid ' + esc(tpl.hairline) + ';"><span style="color:' + esc(tpl.muted) + ';">Code</span><strong class="mono">' + esc(plan.course_code) + '</strong></div>' +
              '<div class="csw-row" style="border-top:1px solid ' + esc(tpl.hairline) + ';"><span style="color:' + esc(tpl.muted) + ';">Course</span><strong>' + esc(plan.course_title) + '</strong></div>' +
              '<div class="csw-row" style="border-top:1px solid ' + esc(tpl.hairline) + ';"><span style="color:' + esc(tpl.muted) + ';">Team</span><strong>' + esc(plan.group_name) + '</strong></div>' +
              '<div class="csw-row" style="border-top:1px solid ' + esc(tpl.hairline) + ';"><span style="color:' + esc(tpl.muted) + ';">Faculty</span><strong>' + esc(plan.faculty_name) + '</strong></div>' +
            '</div>' +
            '<div class="csw-right">' +
              '<div class="csw-sq" style="background:' + esc(tpl.primary) + ';"></div>' +
              '<div style="margin-top:auto;">' +
                '<h3 class="slide-title" style="font-size:clamp(20px,2.3vw,30px);color:' + esc(tpl.primary) + ';margin:0 0 8px;">' + esc(plan.topic) + '</h3>' +
                '<div style="font-family:var(--font-slide);font-size:clamp(11px,1vw,14px);color:' + esc(tpl.secondary) + ';">' + esc(plan.subtitle) + '</div>' +
              '</div>' +
              '<div class="slide-footer" style="border-top:1px solid ' + esc(tpl.hairline) + ';padding-top:6px;color:' + esc(tpl.muted) + ';">' +
                '<span>' + esc(plan.section) + '</span>' +
                numStr +
              '</div>' +
            '</div>' +
          '</div>';
      } else if (style === 'editorial_zine') {
        canvas.innerHTML =
          '<div class="cover-zine" style="border:1px solid ' + esc(tpl.hairline) + ';border-left:6px solid ' + esc(tpl.secondary) + ';">' +
            '<div class="cz-center">' +
              '<div class="slide-eyebrow mono" style="color:' + esc(tpl.secondary) + ';">' + esc(plan.university) + ' · ' + esc(plan.course_code) + '</div>' +
              '<h3 class="slide-title" style="font-size:clamp(20px,2.4vw,30px);color:' + esc(tpl.primary) + ';margin:8px 0;">' + esc(plan.topic) + '</h3>' +
              '<div style="width:48px;height:3px;background:' + esc(tpl.secondary) + ';margin:0 auto 8px;"></div>' +
              '<div style="font-size:clamp(11px,1vw,13px);color:' + esc(tpl.muted) + ';">' + esc(plan.subtitle) + '</div>' +
            '</div>' +
            '<div class="cz-ribbon" style="background:' + esc(tpl.panel) + ';border-top:2px solid ' + esc(tpl.secondary) + ';color:' + esc(tpl.ink) + ';">' +
              '<span>' + esc(plan.group_name) + ' · ' + esc(plan.course_title) + ' · ' + esc(plan.faculty_name) + '</span>' +
              numStr +
            '</div>' +
          '</div>';
      } else {
        canvas.innerHTML =
          trackHtml +
          '<div class="slide-header-row" style="margin-top:8px;">' +
            coverBrand +
            '<span class="slide-eyebrow mono" style="color:' + esc(tpl.muted) + ';">' + esc(plan.course_code) + ' · ' + esc(plan.section) + '</span>' +
          '</div>' +
          '<div class="slide-body-single">' +
            '<div style="width:42px;height:3px;background:' + esc(tpl.primary) + ';"></div>' +
            '<h3 class="slide-title" style="font-size:clamp(22px,2.4vw,32px);color:' + esc(tpl.primary) + ';">' + esc(plan.topic) + '</h3>' +
            '<div style="font-family:var(--font-slide);font-size:clamp(12px,1.2vw,16px);color:' + esc(tpl.secondary) + ';">' + esc(plan.subtitle) + '</div>' +
          '</div>' +
          '<div class="slide-footer" style="color:' + esc(tpl.muted) + ';border-top:1px solid ' + esc(tpl.hairline) + ';padding-top:6px;">' +
            '<span>' + esc(plan.university) + ' · ' + esc(plan.group_name) + '</span>' +
            numStr +
          '</div>';
      }
    } else if (kind === 'credits') {
      scriptLabel = 'Credits and team roster';
      scriptContent = 'Introduce each presenter in the sorted order shown on the slide and acknowledge ' + plan.faculty_name + '.';
      var creditsLogo = logoUrl
        ? '<img src="' + esc(logoUrl) + '" alt="Organization logo" style="height:22px;width:auto;max-width:92px;object-fit:contain;">'
        : '';
      wordText = plan.group_name + ' ' + plan.faculty_name + ' ' + plan.assignments.map(function (a) { return a.name; }).join(' ');

      if (style === 'bento') {
        var bCards = plan.assignments.slice(0, 6).map(function (a) {
          return '<div class="cr-bento-card" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';border-left:3px solid ' + esc(tpl.primary) + ';">' +
            '<strong style="color:' + esc(tpl.ink) + ';">' + esc(a.name) + '</strong>' +
            (a.id ? '<span class="mono" style="color:' + esc(tpl.muted) + ';font-size:10px;">' + esc(a.id) + '</span>' : '') +
            '<span style="color:' + esc(tpl.secondary) + ';font-size:9px;">' + esc(a.range_label) + '</span>' +
          '</div>';
        }).join('');
        canvas.innerHTML =
          trackHtml +
          '<div class="slide-header-row"><span class="slide-eyebrow" style="color:' + esc(tpl.secondary) + ';">Team directory</span>' + creditsLogo + '</div>' +
          '<h3 class="slide-title" style="color:' + esc(tpl.primary) + ';margin:0 0 8px;">' + esc(plan.group_name) + '</h3>' +
          '<div class="cr-bento-grid">' + bCards + '</div>' +
          '<div class="cr-bento-fac" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';">' +
            '<span><strong style="color:' + esc(tpl.ink) + ';">' + esc(plan.faculty_name) + '</strong> · <span style="color:' + esc(tpl.secondary) + ';">' + esc(plan.faculty_designation) + '</span></span>' +
            numStr +
          '</div>';
      } else {
        var rosterHtml = plan.assignments.slice(0, 6).map(function (a, ai) {
          var badge = style === 'infographic_cards' || style === 'wrapped'
            ? '<span class="info-card-num mono" style="background:' + esc(tpl.primary) + ';color:' + priInk + ';margin-right:6px;">' + String(ai + 1).padStart(2, '0') + '</span>'
            : '';
          return '<li>' + badge + '<strong style="color:' + esc(tpl.primary) + ';">' + esc(a.name) + '</strong>' +
            (a.id ? ' <span class="mono" style="color:' + esc(tpl.ink) + ';">' + esc(a.id) + '</span>' : '') +
            ' <span style="color:' + esc(tpl.muted) + ';">· ' + esc(a.range_label) + '</span></li>';
        }).join('');
        canvas.innerHTML =
          trackHtml +
          '<div>' +
            '<div class="slide-header-row">' +
              '<span class="slide-eyebrow" style="color:' + esc(tpl.muted) + ';">' + esc(plan.course_code) + ' · Presentation credits</span>' +
              creditsLogo +
            '</div>' +
            '<h3 class="slide-title" style="color:' + esc(tpl.primary) + ';">' + esc(plan.group_name) + ' — Team and faculty</h3>' +
            '<div class="slide-rule" style="background:' + esc(tpl.hairline) + ';"></div>' +
          '</div>' +
          '<div class="slide-body" style="align-items:start;">' +
            '<ul class="slide-roster-list">' + rosterHtml + '</ul>' +
            '<div style="border-left:1px solid ' + esc(tpl.hairline) + ';padding-left:16px;">' +
              '<div class="slide-eyebrow" style="color:' + esc(tpl.secondary) + ';margin-bottom:6px;">Submitted to</div>' +
              '<div style="font-family:var(--font-slide);font-size:clamp(16px,1.5vw,20px);font-weight:600;color:' + esc(tpl.ink) + ';">' + esc(plan.faculty_name) + '</div>' +
              '<div style="font-family:var(--font-slide);font-size:clamp(11px,1vw,14px);color:' + esc(tpl.secondary) + ';margin-top:4px;">' + esc(plan.faculty_designation) + '</div>' +
              '<div style="font-family:var(--font-slide);font-size:clamp(11px,1vw,13px);color:' + esc(tpl.muted) + ';margin-top:2px;">' + esc(plan.university) + '</div>' +
            '</div>' +
          '</div>' +
          '<div class="slide-footer" style="color:' + esc(tpl.muted) + ';">' +
            '<span>' + esc(plan.course_title) + '</span>' +
            numStr +
          '</div>';
      }
    } else if (kind === 'references') {
      scriptLabel = 'References & academic sources';
      scriptPresenter = plan.assignments[plan.assignments.length - 1] ? plan.assignments[plan.assignments.length - 1].name : plan.group_name;
      scriptContent = 'Briefly mention the primary papers, datasets or documentation cited on this slide.';
      var refsArr = (plan.references_list || []).slice(0, 6);
      wordText = 'References ' + refsArr.join(' ');
      var refRows = refsArr.map(function (rf) {
        return '<div class="ref-row-stage" style="color:' + esc(tpl.ink) + ';border-bottom-color:' + esc(tpl.hairline) + ';">' + esc(rf) + '</div>';
      }).join('');
      canvas.innerHTML =
        trackHtml +
        '<div>' +
          '<span class="slide-eyebrow" style="color:' + esc(tpl.muted) + ';">' + esc(plan.course_code) + ' · Bibliography</span>' +
          '<h3 class="slide-title" style="color:' + esc(tpl.primary) + ';">References &amp; Academic Sources</h3>' +
          '<div class="slide-rule" style="background:' + esc(tpl.hairline) + ';"></div>' +
        '</div>' +
        '<div class="ref-list-stage">' + refRows + '</div>' +
        '<div class="slide-footer" style="color:' + esc(tpl.muted) + ';"><span>' + esc(footerLabel) + '</span>' + numStr + '</div>';
    } else if (kind === 'qa') {
      scriptLabel = 'Key questions & viva defense';
      scriptPresenter = plan.group_name;
      scriptContent = 'Use these prepared prompts to answer lecturer questions clearly and concisely.';
      var qaArr = (plan.qa_prompts || []).slice(0, 3);
      wordText = qaArr.map(function (q) { return q.q + ' ' + q.a; }).join(' ');
      var qaCards = qaArr.map(function (q, qi) {
        var qc = qi % 2 === 0 ? tpl.primary : tpl.secondary;
        return '<div class="qa-card-stage" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';border-left-color:' + esc(qc) + ';">' +
          '<strong style="font-size:clamp(11px,1.05vw,13px);color:' + esc(qc) + ';">Q' + (qi + 1) + '. ' + esc(q.q) + '</strong>' +
          '<span style="font-size:clamp(10px,0.9vw,12px);color:' + esc(tpl.ink) + ';">' + esc(q.a) + '</span>' +
        '</div>';
      }).join('');
      canvas.innerHTML =
        trackHtml +
        '<div>' +
          '<span class="slide-eyebrow" style="color:' + esc(tpl.muted) + ';">' + esc(plan.course_code) + ' · Discussion &amp; viva</span>' +
          '<h3 class="slide-title" style="color:' + esc(tpl.primary) + ';">Key Questions &amp; Viva Defense</h3>' +
          '<div class="slide-rule" style="background:' + esc(tpl.hairline) + ';"></div>' +
        '</div>' +
        '<div class="ref-list-stage" style="gap:10px;">' + qaCards + '</div>' +
        '<div class="slide-footer" style="color:' + esc(tpl.muted) + ';"><span>' + esc(footerLabel) + '</span>' + numStr + '</div>';
    } else if (kind === 'finale') {
      scriptLabel = 'Finale slide';
      scriptPresenter = plan.assignments[plan.assignments.length - 1] ? plan.assignments[plan.assignments.length - 1].name : plan.group_name;
      scriptContent = 'Thank ' + plan.faculty_name + ' and the audience on behalf of ' + plan.group_name + ', then invite questions.';
      var fTitle = plan.finale_title || 'Thank You';
      var fSub = plan.finale_subtitle || 'Questions & academic discussion';
      wordText = fTitle + ' ' + fSub + ' ' + plan.group_name;
      var useTyGif = plan.animation && fTitle.trim().toLowerCase() === 'thank you' && fSub.trim().toLowerCase() === 'questions & academic discussion';
      var finaleVisual = useTyGif
        ? '<img src="' + motionUrl('title_thank_you', tpl, true) + '" alt="Thank You" style="max-width:74%;height:auto;display:block;margin:0 auto;">'
        : '<div style="text-align:center;"><div style="font-family:var(--font-slide);font-size:clamp(28px,3.2vw,42px);font-weight:600;color:' + esc(tpl.primary) + ';">' + esc(fTitle) + '</div><div style="font-size:clamp(11px,1.05vw,14px);color:' + esc(tpl.muted) + ';margin-top:6px;">' + esc(fSub) + '</div></div>';
      canvas.innerHTML =
        trackHtml +
        '<div class="slide-body-single" style="align-items:center;text-align:center;">' +
          finaleVisual +
          '<div style="font-size:11px;font-weight:600;color:' + esc(tpl.secondary) + ';border-top:1px solid ' + esc(tpl.hairline) + ';padding-top:10px;width:85%;">' +
            esc(plan.group_name) + ' · ' + esc(plan.university) + ' · ' + esc(plan.section) +
          '</div>' +
        '</div>' +
        '<div class="slide-footer" style="color:' + esc(tpl.muted) + ';">' +
          '<span>' + esc(plan.course_code) + '</span>' +
          numStr +
        '</div>';
    } else {
      var sl = plan.slides[entry.content_idx] || plan.slides[0];
      var effStyle = sl.layout_override || style;
      canvas.setAttribute('data-layout', effStyle);
      var accent = (entry.content_idx || 0) % 2 === 0 ? tpl.primary : tpl.secondary;
      var hasCustomImg = Boolean(sl.custom_image && sl.custom_image.url);
      var hasDiagram = !hasCustomImg && Boolean(sl.motion_key);
      var mediaElHtml = hasCustomImg
        ? '<img src="' + esc(sl.custom_image.url) + '" alt="' + esc(sl.custom_image.caption || sl.title) + '">'
        : (hasDiagram
          ? '<img src="' + esc(motionUrl(sl.motion_key, tpl, plan.animation)) + '" alt="' + esc(sl.motion_key) + '">'
          : emptyVisualPlaceholderHtml(tpl, false));
      var badgeInk = hexLuminance(accent) > 0.52 ? '#111214' : '#FFFFFF';
      scriptLabel = 'Content slide ' + sl.num + ' — ' + sl.title;
      scriptPresenter = sl.presenter_name + (sl.presenter_id ? ' (' + sl.presenter_id + ')' : '');
      scriptContent = sl.spoken;
      wordText = sl.title + ' ' + sl.bullets.join(' ');
      var pillHtml = showPill
        ? ('<span class="slide-pill mono" style="color:' + esc(accent) + ';background:' + esc(tpl.panel) + ';">' +
            esc(sl.presenter_name) + (sl.presenter_id ? ' · ' + esc(sl.presenter_id) : '') + ' · ' + String(sl.num).padStart(2, '0') + '/' + String(plan.slide_count).padStart(2, '0') +
          '</span>')
        : '';
      var headHtml =
        '<div class="slide-header-row">' +
          '<span class="slide-eyebrow" style="color:' + esc(tpl.muted) + ';">' + esc(plan.course_code) + ' · ' + esc(sl.section) + '</span>' +
          pillHtml +
        '</div>' +
        '<h3 class="slide-title" style="color:' + esc(tpl.primary) + ';">' + esc(sl.title) + '</h3>' +
        '<div class="slide-rule" style="background:' + esc(tpl.hairline) + ';"></div>';

      if (effStyle === 'text_focus') {
        var tfHtml = sl.bullets.slice(0, 4).map(function (b, bi) {
          var bc = bi % 2 === 0 ? accent : tpl.secondary;
          return '<div class="tf-card" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';border-left-color:' + esc(bc) + ';color:' + esc(tpl.ink) + ';">' + esc(b) + '</div>';
        }).join('');
        canvas.innerHTML =
          trackHtml +
          '<div>' + headHtml + '</div>' +
          '<div class="content-text-focus">' + tfHtml + '</div>' +
          '<div class="slide-footer" style="color:' + esc(tpl.muted) + ';"><span>' + esc(footerLabel) + '</span>' + numStr + '</div>';
      } else if (effStyle === 'bento') {
        // Reversed Bento Dashboard: Large Hero Visual Tile LEFT, Insight Cards RIGHT
        var bCardsR = sl.bullets.slice(0, 4).map(function (b) {
          var parts = b.indexOf(':') !== -1 ? [b.slice(0, b.indexOf(':')), b.slice(b.indexOf(':') + 1).trim()] : null;
          var inner = parts
            ? '<strong style="color:' + esc(accent) + ';font-size:10px;display:block;margin-bottom:2px;">' + esc(parts[0]) + '</strong><span>' + esc(parts[1]) + '</span>'
            : '<span>' + esc(b) + '</span>';
          return '<li class="bento-bullet" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';border-left:3px solid ' + esc(accent) + ';">' + inner + '</li>';
        }).join('');
        canvas.innerHTML =
          trackHtml +
          '<div>' + headHtml + '</div>' +
          '<div class="content-bento">' +
            '<div class="bento-hero-media" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';">' + mediaElHtml + '</div>' +
            '<ul class="slide-bullets">' + bCardsR + '</ul>' +
          '</div>' +
          '<div class="slide-footer" style="color:' + esc(tpl.muted) + ';"><span>' + esc(footerLabel) + '</span>' + numStr + '</div>';
      } else if (effStyle === 'infographic_cards') {
        // Top horizontal numbered step cards (up to 4) + Bottom wide visual & optional callout
        var topItems = sl.bullets.slice(0, 4);
        var topCols = Math.max(1, topItems.length);
        var topRow = topItems.map(function (b, bi) {
          var bc = bi % 2 === 0 ? accent : tpl.secondary;
          var bInk = hexLuminance(bc) > 0.52 ? '#111214' : '#FFFFFF';
          return '<div class="ic-top-card" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';border-top:3px solid ' + esc(bc) + ';">' +
            '<span class="info-card-num mono" style="background:' + esc(bc) + ';color:' + bInk + ';">' + String(bi + 1).padStart(2, '0') + '</span>' +
            '<span>' + esc(b) + '</span>' +
          '</div>';
        }).join('');
        var showCap = plan.show_visual_caption !== false;
        var descTxt = hasCustomImg
          ? (sl.custom_image.caption || sl.title)
          : (hasDiagram && state.motionCatalog[sl.motion_key]
            ? state.motionCatalog[sl.motion_key].desc
            : 'Palette-matched icon plate generated on export.');
        var calloutHtml = showCap
          ? ('<div class="ic-callout" style="background:' + esc(tpl.panel) + ';border-color:' + esc(accent) + ';border-left:4px solid ' + esc(accent) + ';">' +
              '<strong style="color:' + esc(accent) + ';font-size:10px;">Key takeaway</strong>' +
              '<span style="color:' + esc(tpl.ink) + ';font-size:11px;">' + esc(descTxt) + '</span>' +
            '</div>')
          : '';
        canvas.innerHTML =
          trackHtml +
          '<div>' + headHtml + '</div>' +
          '<div class="content-infographic">' +
            '<div class="ic-top-row" style="grid-template-columns:repeat(' + topCols + ',minmax(0,1fr));">' + topRow + '</div>' +
            '<div class="ic-bottom-row"' + (showCap ? '' : ' style="grid-template-columns:1fr;"') + '>' +
              '<div class="slide-media-box" style="background:' + esc(tpl.panel) + ';border-color:' + esc(tpl.hairline) + ';">' + mediaElHtml + '</div>' +
              calloutHtml +
            '</div>' +
          '</div>' +
          '<div class="slide-footer" style="color:' + esc(tpl.muted) + ';"><span>' + esc(footerLabel) + '</span>' + numStr + '</div>';
      } else if (effStyle === 'wrapped') {
        var wHtml = sl.bullets.slice(0, 4).map(function (b) {
          return '<li><span style="color:' + esc(accent) + ';font-weight:700;">●</span><span>' + esc(b) + '</span></li>';
        }).join('');
        canvas.innerHTML =
          trackHtml +
          '<div>' + headHtml + '<div class="wrapped-accent-bar" style="background:' + esc(accent) + ';"></div></div>' +
          '<div class="slide-body">' +
            '<div>' +
              '<div class="wrapped-big-num" style="color:' + esc(tpl.secondary) + ';">' + String(sl.num).padStart(2, '0') + '</div>' +
              '<ul class="slide-bullets">' + wHtml + '</ul>' +
            '</div>' +
            '<div class="slide-media-box" style="background:' + esc(tpl.panel) + ';border:2px solid ' + esc(accent) + ';padding:4px;">' + mediaElHtml + '</div>' +
          '</div>' +
          '<div class="slide-footer" style="color:' + esc(tpl.muted) + ';"><span>' + esc(footerLabel) + '</span>' + numStr + '</div>';
      } else if (effStyle === 'minimal_swiss') {
        var swHtml = sl.bullets.slice(0, 4).map(function (b) {
          return '<li><span style="color:' + esc(tpl.primary) + ';font-weight:700;">—</span><span>' + esc(b) + '</span></li>';
        }).join('');
        canvas.innerHTML =
          trackHtml +
          '<div>' + headHtml + '</div>' +
          '<div class="content-swiss">' +
            '<div class="csw-meta" style="border-right:1px solid ' + esc(tpl.hairline) + ';">' +
              '<div class="mono" style="font-size:clamp(22px,2.4vw,30px);font-weight:700;color:' + esc(tpl.primary) + ';line-height:1;">' + String(sl.num).padStart(2, '0') + '</div>' +
              '<div class="mono" style="font-size:9px;color:' + esc(tpl.muted) + ';margin-top:4px;">OF ' + String(plan.slide_count).padStart(2, '0') + '</div>' +
              '<div style="height:1px;background:' + esc(tpl.hairline) + ';margin:10px 0;"></div>' +
              '<div style="font-size:10px;color:' + esc(tpl.muted) + ';">' + esc(sl.section) + '<br>' + esc(sl.presenter_name) + '</div>' +
            '</div>' +
            '<ul class="slide-bullets">' + swHtml + '</ul>' +
            '<div class="slide-media-box" style="background:' + esc(tpl.canvas) + ';border-color:' + esc(tpl.hairline) + ';">' + mediaElHtml + '</div>' +
          '</div>' +
          '<div class="slide-footer" style="color:' + esc(tpl.muted) + ';"><span>' + esc(footerLabel) + '</span>' + numStr + '</div>';
      } else if (effStyle === 'editorial_zine') {
        // Inverted Studio Frame: Visual LEFT, Editorial Copy RIGHT inside inset border
        var zHtml = sl.bullets.slice(0, 4).map(function (b) {
          return '<li><span class="bullet-sq" style="background:' + esc(tpl.secondary) + ';"></span><span>' + esc(b) + '</span></li>';
        }).join('');
        canvas.innerHTML =
          '<div class="zine-left-spine" style="background:' + esc(accent) + ';"></div>' +
          trackHtml +
          '<div>' + headHtml + '</div>' +
          '<div class="content-zine" style="border:1px solid ' + esc(tpl.hairline) + ';border-left:4px solid ' + esc(accent) + ';">' +
            '<div class="slide-media-box" style="background:' + esc(tpl.canvas) + ';border-color:' + esc(accent) + ';border-top:3px solid ' + esc(accent) + ';">' + mediaElHtml + '</div>' +
            '<ul class="slide-bullets" style="border-left:1px solid ' + esc(tpl.hairline) + ';padding-left:14px;">' + zHtml + '</ul>' +
          '</div>' +
          '<div class="slide-footer" style="color:' + esc(tpl.muted) + ';"><span>' + esc(footerLabel) + '</span>' + numStr + '</div>';
      } else {
        var bHtml = sl.bullets.slice(0, 4).map(function (b) {
          return '<li><span class="bullet-sq" style="background:' + esc(accent) + ';"></span><span>' + esc(b) + '</span></li>';
        }).join('');
        canvas.innerHTML =
          trackHtml +
          '<div>' + headHtml + '</div>' +
          '<div class="slide-body">' +
            '<ul class="slide-bullets">' + bHtml + '</ul>' +
            '<div class="slide-media-box" style="background:' + esc(tpl.canvas) + ';border-color:' + esc(tpl.hairline) + ';">' + mediaElHtml + '</div>' +
          '</div>' +
          '<div class="slide-footer" style="color:' + esc(tpl.muted) + ';"><span>' + esc(footerLabel) + '</span>' + numStr + '</div>';
      }
    }

    var words = wordText.trim() ? wordText.trim().split(/\s+/).length : 0;
    $('rulerWords').textContent = words + ' words';
    var qaBadge = $('rulerQaBadge');
    if (words > 90) {
      qaBadge.className = 'qa-badge warn';
      qaBadge.textContent = 'Dense slide';
    } else {
      qaBadge.className = 'qa-badge';
      qaBadge.textContent = 'Rubric ready';
    }

    $('scriptSlideLabel').textContent = scriptLabel;
    $('scriptPresenterLabel').textContent = scriptPresenter;
    $('scriptText').textContent = scriptContent;
  }

  function applyPreset(key) {
    var p = PRESETS[key];
    if (!p) return;
    state.preset = key;
    state.university = p.university;
    state.course_code = p.course_code;
    state.course_title = p.course_title;
    state.faculty_name = p.faculty_name;
    state.faculty_designation = p.faculty_designation;
    state.group_name = p.group_name;
    state.section = p.section;
    state.topic = p.topic;
    state.subtitle = p.subtitle;
    state.slide_count = p.slide_count;
    state.script_mode = 'generate';
    state.script_level = p.script_level;
    state.vocab_level = p.vocab_level;
    state.template_key = p.template_key;
    state.color_overrides = p.color_overrides ? Object.assign({}, p.color_overrides) : {};
    state.slide_overrides = {};
    state.members = p.members.map(function (m) { return { name: m.name, id: m.id }; });
    state.previewIndex = 0;

    syncInputsFromState();
    renderMembers();
    renderTemplateGrid();
    schedulePreview();
  }

  function handleTemplateUpload(file) {
    if (!file) return;
    showError('');
    var fd = new FormData();
    fd.append('file', file);
    fetch('/api/upload-template', { method: 'POST', body: fd })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok) {
          showError(res.data.error || 'Could not upload template');
          return;
        }
        state.custom_template = res.data.template;
        state.template_key = 'custom';
        $('customTplLabel').textContent = res.data.template.filename + ' (' + res.data.template.slide_count + ' pages)';
        $('customTplPill').classList.remove('hidden');
        renderTemplateGrid();
        schedulePreview();
      })
      .catch(function () { showError('Upload failed'); });
  }

  function handleLogoUpload(file) {
    if (!file) return;
    showError('');
    var fd = new FormData();
    fd.append('file', file);
    fetch('/api/upload-logo', { method: 'POST', body: fd })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok) {
          showError(res.data.error || 'Could not upload logo');
          return;
        }
        state.custom_logo = res.data.logo;
        if (state.plan) state.plan.custom_logo = state.custom_logo;
        $('customLogoThumb').src = res.data.logo.url;
        $('customLogoLabel').textContent = res.data.logo.filename;
        $('customLogoPill').classList.remove('hidden');
        saveDraft();
        renderStage();
        schedulePreview();
      })
      .catch(function () { showError('Logo upload failed'); });
  }

  function handleSlideImageUpload(file) {
    if (!file) return;
    showSlideImgStatus('Uploading image...', '');
    var fd = new FormData();
    fd.append('file', file);
    fetch('/api/upload-slide-image', { method: 'POST', body: fd })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok) {
          showSlideImgStatus(res.data.error || 'Could not upload image', 'err');
          return;
        }
        setSlideCustomImage(res.data.image);
        showSlideImgStatus('Applied uploaded image to this slide.', 'ok');
      })
      .catch(function () { showSlideImgStatus('Image upload failed.', 'err'); });
  }

  function handleGenerateSlideImage() {
    var promptTxt = $('editAiPrompt').value.trim();
    if (!promptTxt) {
      showSlideImgStatus('Enter a short description of the visual first.', 'err');
      return Promise.reject(new Error('Empty prompt'));
    }
    var styleKey = $('editAiStyle').value || 'editorial';
    var cols = activeColors();
    var payload = {
      prompt: promptTxt,
      style: styleKey,
      canvas: cols.canvas,
      primary: cols.primary,
      ai_provider: state.aiProvider || 'auto'
    };
    if (state.geminiApiKey) payload.gemini_api_key = state.geminiApiKey;
    if (state.geminiBaseUrl) payload.gemini_base_url = state.geminiBaseUrl;
    if (state.openaiApiKey) payload.openai_api_key = state.openaiApiKey;
    if (state.openaiBaseUrl) payload.openai_base_url = state.openaiBaseUrl;
    showSlideImgStatus('Generating image in the cloud (no local GPU used)...', '');
    return fetch('/api/generate-image', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok) {
          showSlideImgStatus(res.data.error || 'Could not generate image', 'err');
          throw new Error(res.data.error || 'Failed');
        }
        setSlideCustomImage(res.data.image);
        showSlideImgStatus('Generated with ' + sourceLabel(res.data.image.source) + '.', 'ok');
        return res.data.image;
      });
  }

  function handleSearchWiki() {
    var q = $('editWikiQuery').value.trim();
    var grid = $('wikiResultsGrid');
    if (!q) {
      showSlideImgStatus('Enter a search keyword first.', 'err');
      return Promise.reject(new Error('Empty query'));
    }
    showSlideImgStatus('Searching Wikimedia Commons...', '');
    grid.innerHTML = '';
    return fetch('/api/search-images?q=' + encodeURIComponent(q))
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok) {
          showSlideImgStatus(res.data.error || 'Search failed', 'err');
          throw new Error(res.data.error || 'Search failed');
        }
        var items = res.data.results || [];
        if (!items.length) {
          showSlideImgStatus('No photos found. Try a broader single keyword.', '');
          return items;
        }
        showSlideImgStatus('Click any thumbnail to apply it to this slide.', '');
        items.forEach(function (item) {
          var tile = document.createElement('button');
          tile.type = 'button';
          tile.className = 'wiki-tile ui-focus';
          tile.title = item.title;
          tile.innerHTML =
            '<img src="' + esc(item.thumb_url) + '" alt="' + esc(item.title) + '" loading="lazy">' +
            '<span class="wiki-tile-title">' + esc(item.title) + '</span>';
          tile.addEventListener('click', function () {
            grid.querySelectorAll('button').forEach(function (b) { b.disabled = true; });
            showSlideImgStatus('Importing selected image...', '');
            fetch('/api/import-image', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ thumb_url: item.thumb_url, title: item.title })
            })
              .then(function (ir) { return ir.json().then(function (id) { return { ok: ir.ok, data: id }; }); })
              .then(function (ires) {
                grid.querySelectorAll('button').forEach(function (b) { b.disabled = false; });
                if (!ires.ok) {
                  showSlideImgStatus(ires.data.error || 'Could not import image', 'err');
                  return;
                }
                setSlideCustomImage(ires.data.image);
                showSlideImgStatus('Applied Wikimedia Commons image to this slide.', 'ok');
              })
              .catch(function () {
                grid.querySelectorAll('button').forEach(function (b) { b.disabled = false; });
                showSlideImgStatus('Could not import image.', 'err');
              });
          });
          grid.appendChild(tile);
        });
        return items;
      });
  }

  var genBusy = false;
  var aiTaskBusy = false;
  var genPctTimer = null;
  var genDisplayedPct = 0;
  var genTargetPct = 0;
  var genStepsOrder = [];
  var genActiveInline = null;

  function setGenVisualPct(pct) {
    var clamped = Math.max(0, Math.min(100, Math.round(pct)));
    genDisplayedPct = clamped;
    var pctTxt = String(clamped).padStart(2, '0') + '%';
    if ($('stageGenPct')) $('stageGenPct').textContent = pctTxt;
    if ($('sideGenPct')) $('sideGenPct').textContent = clamped + '%';
    if ($('stageGenBar')) $('stageGenBar').style.width = clamped + '%';
    if ($('sideGenBar')) $('sideGenBar').style.width = clamped + '%';
    if (genActiveInline) {
      if ($(genActiveInline.pct)) $(genActiveInline.pct).textContent = clamped + '%';
      if ($(genActiveInline.bar)) $(genActiveInline.bar).style.width = clamped + '%';
    }
  }

  function renderStepChipsList(steps) {
    genStepsOrder = steps || [];
    var box = $('stageGenSteps');
    if (!box) return;
    box.innerHTML = genStepsOrder.map(function (st) {
      return '<span class="gen-step-chip" data-step="' + esc(st.key) + '" data-status="pending">' +
        '<span class="gen-step-dot" aria-hidden="true"></span>' +
        '<span>' + esc(st.label) + '</span>' +
      '</span>';
    }).join('');
  }

  function renderGenSteps(cfg) {
    var steps = [{ key: 'plan', label: 'Plan' }];
    if (cfg.auto_generate_images) steps.push({ key: 'visuals', label: 'AI visuals' });
    if (cfg.outputs.indexOf('pptx') !== -1) steps.push({ key: 'pptx', label: 'PPTX + QA' });
    if (cfg.outputs.indexOf('pdf') !== -1) steps.push({ key: 'pdf', label: 'PDF deck' });
    if (cfg.outputs.indexOf('docx') !== -1) steps.push({ key: 'docx', label: 'Word script' });
    renderStepChipsList(steps);
  }

  function startTaskProgress(title, steps, initialLabel, initialDetail, inlineIds) {
    aiTaskBusy = true;
    genActiveInline = inlineIds || null;
    updateReviewExportState();
    genDisplayedPct = 0;
    genTargetPct = 6;
    if ($('stageGenTitle')) $('stageGenTitle').textContent = title || 'Working...';
    renderStepChipsList(steps || []);
    if ($('stageGenBar')) $('stageGenBar').removeAttribute('data-complete');
    if (genActiveInline && $(genActiveInline.bar)) $(genActiveInline.bar).removeAttribute('data-complete');
    setGenVisualPct(6);
    setGenProgressUi(6, (steps && steps[0]) ? steps[0].key : 'plan', initialLabel || 'Starting...', initialDetail || '');
    var overlay = $('stageProgressOverlay');
    if (overlay) {
      overlay.classList.add('is-visible');
      overlay.setAttribute('aria-hidden', 'false');
    }
    if (genActiveInline && $(genActiveInline.box)) $(genActiveInline.box).classList.remove('hidden');

    clearInterval(genPctTimer);
    genPctTimer = setInterval(function () {
      var softCap = Math.min(92, genTargetPct + 8);
      if (genDisplayedPct < softCap) {
        setGenVisualPct(genDisplayedPct + 1);
      }
    }, 180);
  }

  function finishTaskProgress(success, doneLabel, doneDetail, inlineIds) {
    clearInterval(genPctTimer);
    genPctTimer = null;
    aiTaskBusy = false;
    var targetInline = inlineIds || genActiveInline;
    if (!success) {
      var ovErr = $('stageProgressOverlay');
      if (ovErr) {
        ovErr.classList.remove('is-visible');
        ovErr.setAttribute('aria-hidden', 'true');
      }
      if (targetInline && $(targetInline.box)) $(targetInline.box).classList.add('hidden');
      genActiveInline = null;
      updateReviewExportState();
      return Promise.resolve();
    }
    if ($('stageGenBar')) $('stageGenBar').setAttribute('data-complete', 'true');
    if (targetInline && $(targetInline.bar)) $(targetInline.bar).setAttribute('data-complete', 'true');
    setGenProgressUi(100, 'done', doneLabel || 'Complete', doneDetail || '');
    setGenVisualPct(100);
    return new Promise(function (resolve) {
      setTimeout(function () {
        var ov = $('stageProgressOverlay');
        if (ov) {
          ov.classList.remove('is-visible');
          ov.setAttribute('aria-hidden', 'true');
        }
        if (targetInline && $(targetInline.box)) $(targetInline.box).classList.add('hidden');
        genActiveInline = null;
        updateReviewExportState();
        resolve();
      }, 380);
    });
  }

  function updateGenStepChips(stage) {
    var box = $('stageGenSteps');
    if (!box) return;
    var activeKey = stage;
    var markDoneAll = stage === 'done';
    var finishedKey = null;
    if (stage === 'pptx_done') { finishedKey = 'pptx'; activeKey = null; }
    else if (stage === 'pdf_done') { finishedKey = 'pdf'; activeKey = null; }
    else if (stage === 'docx_done') { finishedKey = 'docx'; activeKey = null; }

    var activeIdx = genStepsOrder.findIndex(function (s) { return s.key === (activeKey || finishedKey); });
    genStepsOrder.forEach(function (st, idx) {
      var chip = box.querySelector('[data-step="' + st.key + '"]');
      if (!chip) return;
      var status = 'pending';
      if (markDoneAll) status = 'done';
      else if (activeIdx !== -1 && idx < activeIdx) status = 'done';
      else if (finishedKey && st.key === finishedKey) status = 'done';
      else if (activeKey && st.key === activeKey) status = 'active';
      chip.setAttribute('data-status', status);
    });
  }

  function setGenProgressUi(pct, stage, label, detail) {
    genTargetPct = Math.max(genTargetPct, Math.min(100, Math.round(pct)));
    if (genTargetPct > genDisplayedPct) {
      setGenVisualPct(genTargetPct);
    }
    if (label) {
      if ($('stageGenLabel')) $('stageGenLabel').textContent = label;
      if ($('sideGenLabel')) $('sideGenLabel').textContent = label;
      if (genActiveInline && $(genActiveInline.label)) $(genActiveInline.label).textContent = label;
    }
    if (detail != null && $('stageGenDetail')) $('stageGenDetail').textContent = detail;
    if (stage) updateGenStepChips(stage);
  }

  function showGenProgress(cfg) {
    genActiveInline = null;
    genDisplayedPct = 0;
    genTargetPct = 4;
    if ($('stageGenTitle')) $('stageGenTitle').textContent = 'Building presentation package';
    renderGenSteps(cfg);
    if ($('stageGenBar')) $('stageGenBar').removeAttribute('data-complete');
    if ($('sideGenBar')) $('sideGenBar').removeAttribute('data-complete');
    setGenVisualPct(4);
    setGenProgressUi(4, 'plan', 'Starting presentation build...', 'Preparing slides and motion kit');
    var overlay = $('stageProgressOverlay');
    if (overlay) {
      overlay.classList.add('is-visible');
      overlay.setAttribute('aria-hidden', 'false');
    }
    if ($('sidebarProgressBox')) $('sidebarProgressBox').classList.remove('hidden');

    clearInterval(genPctTimer);
    genPctTimer = setInterval(function () {
      var softCap = Math.min(96, genTargetPct + 7);
      if (genDisplayedPct < softCap) {
        setGenVisualPct(genDisplayedPct + 1);
      }
    }, 220);
  }

  function hideGenProgress() {
    clearInterval(genPctTimer);
    genPctTimer = null;
    var overlay = $('stageProgressOverlay');
    if (overlay) {
      overlay.classList.remove('is-visible');
      overlay.setAttribute('aria-hidden', 'true');
    }
    if ($('sidebarProgressBox')) $('sidebarProgressBox').classList.add('hidden');
  }

  function syncBothGenButtons(mode) {
    ['btnGenerateFromReview'].forEach(function (id) {
      var btn = $(id);
      if (!btn) return;
      var box = btn.querySelector('.ui-btn-state') || btn;
      if (mode === 'pending') {
        btn.style.minWidth = btn.getBoundingClientRect().width + 'px';
        box.setAttribute('data-state', 'pending');
        btn.setAttribute('aria-busy', 'true');
      } else if (mode === 'done') {
        box.setAttribute('data-state', 'done');
        btn.removeAttribute('aria-busy');
        setTimeout(function () {
          box.removeAttribute('data-state');
          btn.style.minWidth = '';
        }, 1600);
      } else {
        box.removeAttribute('data-state');
        btn.removeAttribute('aria-busy');
        btn.style.minWidth = '';
      }
    });
  }

  function streamGenerateRequest(cfg) {
    return fetch('/api/generate-stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(cfg)
    }).then(function (res) {
      if (!res.ok) {
        return res.json().catch(function () { return {}; }).then(function (d) {
          throw new Error(d.error || ('Generation failed (HTTP ' + res.status + ')'));
        });
      }

      var finalResult = null;
      function handleEventLine(line) {
        var trimmed = String(line || '').trim();
        if (!trimmed) return;
        var evt = null;
        try { evt = JSON.parse(trimmed); } catch (e) { return; }
        if (evt.type === 'progress') {
          setGenProgressUi(evt.pct, evt.stage, evt.label, evt.detail || '');
        } else if (evt.type === 'error') {
          throw new Error(evt.error || 'Generation failed');
        } else if (evt.type === 'result') {
          finalResult = evt.data;
        }
      }

      if (!res.body || !res.body.getReader) {
        return res.text().then(function (txt) {
          txt.split('\n').forEach(handleEventLine);
          if (!finalResult) throw new Error('No response from presentation builder');
          return finalResult;
        });
      }

      var reader = res.body.getReader();
      var decoder = new TextDecoder('utf-8');
      var buf = '';

      function pump() {
        return reader.read().then(function (chunk) {
          if (chunk.done) {
            if (buf.trim()) handleEventLine(buf);
            if (!finalResult) throw new Error('Stream ended before completion');
            return finalResult;
          }
          buf += decoder.decode(chunk.value, { stream: true });
          var lines = buf.split('\n');
          buf = lines.pop() || '';
          lines.forEach(handleEventLine);
          return pump();
        });
      }

      return pump();
    });
  }

  function renderGenerateResult(data) {
    var box = $('resultBox');
    var list = $('resultItems');
    var desktopApi = (window.pywebview && window.pywebview.api) ? window.pywebview.api : null;
    var openFolderBtn = $('btnOpenFolder');
    if (openFolderBtn) {
      openFolderBtn.classList.toggle('hidden', !desktopApi);
      openFolderBtn.onclick = desktopApi ? function () { desktopApi.open_output_folder(); } : null;
    }
    if (data.plan) {
      state.plan = data.plan;
      renderStage();
      renderEditor();
    }
    list.innerHTML = '';
    if (data.image_generation) {
      var ig = data.image_generation;
      var note = document.createElement('div');
      note.className = 'result-img-note';
      if (ig.wiki_count > 0 || ig.icon_count > 0) {
        var parts = [];
        if (ig.ai_count > 0) parts.push(ig.ai_count + ' AI');
        if (ig.wiki_count > 0) parts.push(ig.wiki_count + ' verified photos');
        if (ig.icon_count > 0) parts.push(ig.icon_count + ' vector icons');
        note.textContent = 'Slide visuals: ' + parts.join(' + ') +
          (ig.fallback > 0 ? ' (' + ig.fallback + ' built-in diagrams).' : '.');
      } else {
        note.textContent = ig.fallback > 0
          ? 'AI images: ' + ig.generated + '/' + ig.requested + ' generated (' + ig.fallback + ' used built-in diagrams).'
          : 'AI images: ' + ig.generated + '/' + ig.requested + ' generated cleanly.';
      }
      list.appendChild(note);
    }
    data.files.forEach(function (f) {
      var row = document.createElement('div');
      row.className = 'result-item';
      var info = document.createElement('div');
      info.style.minWidth = '0';
      info.innerHTML =
        '<div class="result-name">' + esc(f.filename) + '</div>' +
        '<div class="result-meta mono">' + f.format.toUpperCase() + ' · ' + f.size_kb + ' KB</div>';
      row.appendChild(info);

      var actions = document.createElement('div');
      actions.style.display = 'flex';
      actions.style.alignItems = 'center';
      actions.style.gap = '6px';
      actions.style.flex = 'none';

      if (desktopApi) {
        var openBtn = document.createElement('button');
        openBtn.type = 'button';
        openBtn.className = 'btn btn-ghost ui-press ui-focus';
        openBtn.style.height = '30px';
        openBtn.style.padding = '0 10px';
        openBtn.style.fontSize = '12px';
        openBtn.textContent = 'Open';
        openBtn.addEventListener('click', function () { desktopApi.open_file(f.filename); });
        actions.appendChild(openBtn);

        var saveBtn = document.createElement('button');
        saveBtn.type = 'button';
        saveBtn.className = 'btn btn-secondary ui-press ui-focus';
        saveBtn.style.height = '30px';
        saveBtn.style.padding = '0 12px';
        saveBtn.style.fontSize = '12px';
        saveBtn.textContent = 'Save as';
        saveBtn.addEventListener('click', function () {
          desktopApi.save_file(f.filename).then(function (out) {
            if (out && out.saved) {
              saveBtn.textContent = 'Saved';
              setTimeout(function () { saveBtn.textContent = 'Save as'; }, 1600);
            }
          });
        });
        actions.appendChild(saveBtn);
      } else {
        var dlLink = document.createElement('a');
        dlLink.className = 'btn btn-secondary ui-press ui-focus';
        dlLink.style.height = '30px';
        dlLink.style.padding = '0 12px';
        dlLink.style.fontSize = '12px';
        dlLink.style.textDecoration = 'none';
        dlLink.href = f.url;
        dlLink.textContent = 'Download';
        actions.appendChild(dlLink);
      }

      row.appendChild(actions);
      list.appendChild(row);
    });
    var qb = $('resultQaBadge');
    var qaDet = $('qaDetails');
    var qaPre = $('qaReportPre');
    if (data.qa && data.qa.exit_code === 0) {
      qb.className = 'qa-badge';
      qb.textContent = 'QA 0 failures';
    } else if (data.qa) {
      qb.className = 'qa-badge err';
      qb.textContent = 'QA check warnings';
    } else {
      qb.className = 'qa-badge';
      qb.textContent = 'Exported';
    }
    if (data.qa && data.qa.report) {
      qaPre.textContent = data.qa.report;
      qaDet.classList.remove('hidden');
    } else {
      qaDet.classList.add('hidden');
    }
    box.classList.remove('hidden');
    setTimeout(function () {
      try { box.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); } catch (e) {}
    }, 60);
  }

  function runGenerate() {
    if (genBusy) return Promise.resolve();
    if (aiTaskBusy) {
      showError('Wait for AI script or image generation to finish before exporting.');
      return Promise.reject(new Error('AI task busy'));
    }
    showError('');
    var cfg = collectConfig();
    if (cfg.script_mode === 'generate' && !state.aiScriptDrafted && !Object.keys(state.slide_overrides || {}).length) {
      showError('Generate your script with Gemini / ChatGPT first (Step 1), or switch to Use own script / Import notes.');
      if ($('btnDraftAiSlides')) BetterUI.shake($('btnDraftAiSlides'));
      if ($('btnGenerateFromReview')) BetterUI.shake($('btnGenerateFromReview'));
      return Promise.reject(new Error('Draft script first'));
    }
    if (state.previewTab !== 'review') {
      switchPreviewTab('review');
      showError('Review your slides and visuals here before generating the final presentation.');
      return Promise.reject(new Error('Review required'));
    }
    if (!cfg.outputs.length) {
      showError('Select at least one output format (PPTX, PDF or Word)');
      if ($('btnGenerateFromReview')) BetterUI.shake($('btnGenerateFromReview'));
      return Promise.reject(new Error('No format'));
    }

    genBusy = true;
    updateReviewExportState();
    var startMs = (window.performance && performance.now) ? performance.now() : Date.now();
    syncBothGenButtons('pending');
    showGenProgress(cfg);

    return streamGenerateRequest(cfg)
      .then(function (data) {
        clearInterval(genPctTimer);
        genPctTimer = null;
        var fileCount = (data.files || []).length;
        setGenVisualPct(100);
        genTargetPct = 100;
        if ($('stageGenBar')) $('stageGenBar').setAttribute('data-complete', 'true');
        if ($('sideGenBar')) $('sideGenBar').setAttribute('data-complete', 'true');
        setGenProgressUi(
          100,
          'done',
          'Deliverables ready',
          fileCount + ' file' + (fileCount === 1 ? '' : 's') + ' saved to pptx_output/'
        );

        var nowMs = (window.performance && performance.now) ? performance.now() : Date.now();
        var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        var holdMs = reduce ? 120 : Math.max(380, 820 - (nowMs - startMs));

        return new Promise(function (resolve) {
          setTimeout(function () {
            hideGenProgress();
            renderGenerateResult(data);
            syncBothGenButtons('done');
            genBusy = false;
            updateReviewExportState();
            resolve(data);
          }, holdMs);
        });
      })
      .catch(function (err) {
        hideGenProgress();
        syncBothGenButtons('idle');
        if ($('btnGenerateFromReview')) BetterUI.shake($('btnGenerateFromReview'));
        showError((err && err.message) ? err.message : 'Generation failed');
        genBusy = false;
        updateReviewExportState();
      });
  }

  function wireDropzone(zoneEl, inputEl, onFile) {
    zoneEl.addEventListener('click', function () { inputEl.click(); });
    zoneEl.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); inputEl.click(); }
    });
    inputEl.addEventListener('change', function () {
      var f = inputEl.files && inputEl.files[0];
      inputEl.value = '';
      if (f) onFile(f);
    });
    ['dragenter', 'dragover'].forEach(function (ev) {
      zoneEl.addEventListener(ev, function (e) { e.preventDefault(); zoneEl.classList.add('is-dragover'); });
    });
    ['dragleave', 'drop'].forEach(function (ev) {
      zoneEl.addEventListener(ev, function (e) { e.preventDefault(); zoneEl.classList.remove('is-dragover'); });
    });
    zoneEl.addEventListener('drop', function (e) {
      if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) onFile(e.dataTransfer.files[0]);
    });
  }

  function wireControls() {
    BetterUI.init(document);

    BetterUI.segmented($('segPreset'), {
      onChange: function (_, b) { applyPreset(b.getAttribute('data-preset')); }
    });
    BetterUI.segmented($('segSort'), {
      onChange: function (_, b) { state.member_sort = b.getAttribute('data-value'); schedulePreview(); }
    });
    COLOR_ROLES.forEach(function (role) {
      var picker = document.querySelector('[data-color-role="' + role + '"]');
      var hexIn = document.querySelector('[data-hex-role="' + role + '"]');
      if (picker) {
        picker.addEventListener('input', function () {
          if (hexIn) hexIn.value = picker.value.toUpperCase();
          applyColorChange(role, picker.value);
        });
      }
      if (hexIn) {
        hexIn.addEventListener('input', function () {
          if (HEX_RE.test(hexIn.value.trim())) {
            applyColorChange(role, hexIn.value);
          }
        });
      }
    });
    if ($('btnResetColors')) {
      $('btnResetColors').addEventListener('click', function () {
        state.color_overrides = {};
        fetchPreview().then(syncColorPickers);
      });
    }
    BetterUI.segmented($('segScriptMode'), {
      onChange: function (_, b) {
        state.script_mode = b.getAttribute('data-value');
        $('ownScriptWrap').classList.toggle('hidden', state.script_mode !== 'own');
        updateAiGateBanners();
        schedulePreview();
      }
    });
    BetterUI.segmented($('segScriptLevel'), {
      onChange: function (_, b) { state.script_level = b.getAttribute('data-value'); schedulePreview(); }
    });
    BetterUI.segmented($('segVocabLevel'), {
      onChange: function (_, b) { state.vocab_level = b.getAttribute('data-value'); schedulePreview(); }
    });
    BetterUI.segmented($('segPreviewTab'), {
      onChange: function (_, b) {
        switchPreviewTab(b.getAttribute('data-tab'));
      }
    });

    // Theme toggle (dark default)
    var themeBtn = $('btnThemeToggle');
    if (themeBtn) {
      themeBtn.addEventListener('click', function () {
        var cur = document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark';
        applyTheme(cur === 'dark' ? 'light' : 'dark');
      });
    }

    // AI connect popover (Gemini + ChatGPT / OpenAI, session-only memory)
    var pop = $('aiKeyPopover');
    var keyBtn = $('btnAiKey');
    if ($('segAiProvider')) {
      BetterUI.segmented($('segAiProvider'), {
        onChange: function (_, b) {
          state.aiProvider = b.getAttribute('data-provider') || 'auto';
          refreshAiHint();
        }
      });
    }
    function togglePopover(open) {
      pop.classList.toggle('hidden', !open);
      keyBtn.setAttribute('aria-expanded', String(open));
      if (open) {
        requestAnimationFrame(function () {
          setSegActive($('segAiProvider'), 'data-provider', state.aiProvider || 'auto');
        });
        $('geminiKeyInput').focus();
      }
    }
    keyBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      togglePopover(pop.classList.contains('hidden'));
    });
    $('btnCloseAiKey').addEventListener('click', function () { togglePopover(false); });
    if ($('btnTestAiKey')) {
      $('btnTestAiKey').addEventListener('click', function () {
        var btn = this;
        var statusEl = $('aiTestStatus');
        state.geminiApiKey = $('geminiKeyInput').value.trim();
        state.geminiBaseUrl = $('geminiBaseUrlInput') ? $('geminiBaseUrlInput').value.trim() : '';
        state.openaiApiKey = $('openaiKeyInput') ? $('openaiKeyInput').value.trim() : '';
        state.openaiBaseUrl = $('openaiBaseUrlInput') ? $('openaiBaseUrlInput').value.trim() : '';
        updateAiButtonUi();
        refreshAiHint();
        if (statusEl) {
          statusEl.textContent = 'Testing API key...';
          statusEl.style.color = 'var(--text-secondary)';
          statusEl.classList.remove('hidden');
        }
        btn.disabled = true;
        fetch('/api/test-ai-connection', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            ai_provider: state.aiProvider || 'auto',
            gemini_api_key: state.geminiApiKey,
            gemini_base_url: state.geminiBaseUrl,
            openai_api_key: state.openaiApiKey,
            openai_base_url: state.openaiBaseUrl
          })
        })
          .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
          .then(function (res) {
            btn.disabled = false;
            if (!statusEl) return;
            if (res.ok) {
              statusEl.textContent = res.data.message || 'API key verified and ready.';
              statusEl.style.color = 'var(--status-ok)';
            } else {
              statusEl.textContent = res.data.error || 'Key verification failed.';
              statusEl.style.color = 'var(--status-err)';
            }
            statusEl.classList.remove('hidden');
          })
          .catch(function () {
            btn.disabled = false;
            if (statusEl) {
              statusEl.textContent = 'Could not reach server to test key.';
              statusEl.style.color = 'var(--status-err)';
              statusEl.classList.remove('hidden');
            }
          });
      });
    }
    $('btnSaveAiKey').addEventListener('click', function () {
      state.geminiApiKey = $('geminiKeyInput').value.trim();
      state.geminiBaseUrl = $('geminiBaseUrlInput') ? $('geminiBaseUrlInput').value.trim() : '';
      state.openaiApiKey = $('openaiKeyInput') ? $('openaiKeyInput').value.trim() : '';
      state.openaiBaseUrl = $('openaiBaseUrlInput') ? $('openaiBaseUrlInput').value.trim() : '';
      updateAiButtonUi();
      refreshAiHint();
      togglePopover(false);
    });
    $('btnClearAiKey').addEventListener('click', function () {
      state.aiProvider = 'auto';
      state.geminiApiKey = '';
      state.geminiBaseUrl = '';
      state.openaiApiKey = '';
      state.openaiBaseUrl = '';
      $('geminiKeyInput').value = '';
      if ($('geminiBaseUrlInput')) $('geminiBaseUrlInput').value = '';
      if ($('openaiKeyInput')) $('openaiKeyInput').value = '';
      if ($('openaiBaseUrlInput')) $('openaiBaseUrlInput').value = '';
      setSegActive($('segAiProvider'), 'data-provider', 'auto');
      updateAiButtonUi();
      refreshAiHint();
      togglePopover(false);
    });
    document.addEventListener('click', function (e) {
      if (!pop.classList.contains('hidden') && !pop.contains(e.target) && !keyBtn.contains(e.target)) {
        togglePopover(false);
      }
    });

    // Reset button
    $('btnResetAll').addEventListener('click', function () {
      try { localStorage.removeItem(STORAGE_KEY); } catch (e) {}
      var defaults = cloneDefaults();
      Object.keys(defaults).forEach(function (k) { state[k] = defaults[k]; });
      state.previewIndex = 0;
      state.lastEditorSlideNum = null;
      $('logoFileInput').value = '';
      $('templateFileInput').value = '';
      if ($('slideImgFileInput')) $('slideImgFileInput').value = '';
      if ($('wikiResultsGrid')) $('wikiResultsGrid').innerHTML = '';
      if ($('resultBox')) $('resultBox').classList.add('hidden');
      showError('');
      syncInputsFromState();
      renderMembers();
      renderTemplateGrid();
      schedulePreview();
    });

    $('animSwitch').addEventListener('click', function () {
      state.animation = !state.animation;
      this.setAttribute('aria-checked', String(state.animation));
      schedulePreview();
    });

    if ($('autoImgSwitch')) {
      $('autoImgSwitch').addEventListener('click', function () {
        state.auto_generate_images = !state.auto_generate_images;
        this.setAttribute('aria-checked', String(state.auto_generate_images));
        saveDraft();
      });
    }
    if ($('deckImageStyle')) {
      $('deckImageStyle').addEventListener('change', function () {
        state.image_style = this.value || 'editorial';
        if ($('editAiStyle')) $('editAiStyle').value = state.image_style;
        saveDraft();
      });
    }
    if ($('editAiStyle')) {
      $('editAiStyle').addEventListener('change', function () {
        state.image_style = this.value || 'editorial';
        if ($('deckImageStyle')) $('deckImageStyle').value = state.image_style;
        saveDraft();
      });
    }
    if ($('segSlideMediaMode')) {
      BetterUI.segmented($('segSlideMediaMode'), {
        onChange: function (_, b) { setSlideMediaMode(b.getAttribute('data-mode')); }
      });
    }
    if ($('btnGenerateSlideImg')) {
      $('btnGenerateSlideImg').addEventListener('click', function () {
        BetterUI.runWithState(this, function () { return handleGenerateSlideImage(); });
      });
    }
    if ($('btnSearchWiki')) {
      $('btnSearchWiki').addEventListener('click', function () {
        BetterUI.runWithState(this, function () { return handleSearchWiki(); });
      });
    }
    if ($('editWikiQuery')) {
      $('editWikiQuery').addEventListener('keydown', function (e) {
        if (e.key === 'Enter') {
          e.preventDefault();
          BetterUI.runWithState($('btnSearchWiki'), function () { return handleSearchWiki(); });
        }
      });
    }
    if ($('btnClearSlideImg')) {
      $('btnClearSlideImg').addEventListener('click', function () {
        setSlideCustomImage(null);
        showSlideImgStatus('Switched back to built-in diagram.', '');
      });
    }
    if ($('editIconQuery')) {
      $('editIconQuery').addEventListener('input', function () {
        var q = this.value;
        clearTimeout(iconSearchTimer);
        iconSearchTimer = setTimeout(function () { handleSearchIcons(q); }, 140);
      });
    }
    if ($('btnOpenAiFromScript')) {
      $('btnOpenAiFromScript').addEventListener('click', function (e) {
        e.stopPropagation();
        openAiKeyPopover();
      });
    }
    if ($('btnOpenAiFromVisual')) {
      $('btnOpenAiFromVisual').addEventListener('click', function (e) {
        e.stopPropagation();
        openAiKeyPopover();
      });
    }
    if ($('btnGenerateAllImages')) {
      $('btnGenerateAllImages').addEventListener('click', function () {
        BetterUI.runWithState(this, function () { return handleGenerateAllImages(); });
      });
    }
    if ($('btnFillFreeIcons')) {
      $('btnFillFreeIcons').addEventListener('click', function () {
        BetterUI.runWithState(this, function () { return handleFillFreeIcons(); });
      });
    }
    if ($('btnGenerateFromReview')) {
      $('btnGenerateFromReview').addEventListener('click', function () { runGenerate(); });
    }
    if ($('reviewUploadInput')) {
      $('reviewUploadInput').addEventListener('change', function () {
        var f = this.files && this.files[0];
        var num = state.reviewUploadSlideNum;
        if (!f || !num) return;
        var fd = new FormData();
        fd.append('file', f);
        fetch('/api/upload-slide-image', { method: 'POST', body: fd })
          .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
          .then(function (res) {
            if (!res.ok) { showError(res.data.error || 'Image upload failed'); return; }
            var sl = state.plan ? (state.plan.slides || []).find(function (s) { return s.num === num; }) : null;
            if (sl) {
              var ov = ensureOverrideForSlide(sl);
              ov.custom_image = res.data.image;
              sl.custom_image = res.data.image;
              saveDraft();
              renderStage();
              renderReviewAll();
            }
          })
          .catch(function () { showError('Image upload failed.'); });
      });
    }
    ['scriptKeyPointsInput', 'scriptToneSelect', 'scriptExtraPromptInput'].forEach(function (id) {
      var el = $(id);
      if (!el) return;
      el.addEventListener(id === 'scriptToneSelect' ? 'change' : 'input', function () {
        if (id === 'scriptKeyPointsInput') state.script_key_points = el.value;
        else if (id === 'scriptToneSelect') state.script_tone = el.value;
        else state.script_extra_instructions = el.value;
        saveDraft();
      });
    });
    if ($('btnDraftAiSlides')) {
      $('btnDraftAiSlides').addEventListener('click', function () {
        BetterUI.runWithState(this, function () { return handleDraftAiSlides(); });
      });
    }
    document.querySelectorAll('.ai-preset-chip').forEach(function (chip) {
      chip.addEventListener('click', function () {
        var urlVal = chip.getAttribute('data-oai-base') || '';
        if ($('openaiBaseUrlInput')) $('openaiBaseUrlInput').value = urlVal;
        state.openaiBaseUrl = urlVal;
        setSegActive($('segAiProvider'), 'data-provider', 'openai');
        state.aiProvider = 'openai';
        refreshAiHint();
      });
    });
    document.querySelectorAll('#tplCatFilter .tpl-cat-chip').forEach(function (chip) {
      chip.addEventListener('click', function () {
        state.tplCategory = chip.getAttribute('data-cat') || 'all';
        document.querySelectorAll('#tplCatFilter .tpl-cat-chip').forEach(function (b) {
          b.setAttribute('aria-pressed', String(b === chip));
        });
        renderTemplateGrid();
      });
    });
    if ($('tplSearchInput')) {
      $('tplSearchInput').addEventListener('input', function () {
        state.tplSearch = this.value;
        renderTemplateGrid();
      });
    }

    document.querySelectorAll('.ui-check[data-format]').forEach(function (chk) {
      chk.addEventListener('click', function () {
        var fmt = chk.getAttribute('data-format');
        state.outputs[fmt] = !state.outputs[fmt];
        chk.setAttribute('aria-checked', String(state.outputs[fmt]));
        saveDraft();
      });
    });

    ['universityInput', 'courseCodeInput', 'courseTitleInput', 'facultyNameInput',
      'facultyDesigInput', 'groupNameInput', 'sectionInput', 'topicInput',
      'subtitleInput', 'slideCountRange', 'ownScriptInput'].forEach(function (id) {
      $(id).addEventListener('input', schedulePreview);
    });

    $('btnAddMember').addEventListener('click', function () {
      state.members.push({ name: 'New member', id: '' });
      renderMembers();
      schedulePreview();
    });

    $('btnPrevSlide').addEventListener('click', function () {
      if (state.previewIndex > 0) {
        state.previewIndex--;
        renderStage();
        renderEditor();
      }
    });
    $('btnNextSlide').addEventListener('click', function () {
      if (state.plan && state.previewIndex < state.plan.total_deck_slides - 1) {
        state.previewIndex++;
        renderStage();
        renderEditor();
      }
    });

    // Inline editor bindings
    $('btnJumpContentSlide').addEventListener('click', function () {
      if (!state.plan) return;
      var seq = state.plan.deck_sequence || [];
      var targetIdx = seq.findIndex(function (e) { return e.kind === 'content'; });
      if (targetIdx !== -1) {
        state.previewIndex = targetIdx;
        renderStage();
        renderEditor();
      }
    });
    ['editSlideTitle', 'editSlideBullets', 'editSlideSpoken'].forEach(function (id) {
      $(id).addEventListener('input', applyEditorChange);
    });
    $('editSlideDiagram').addEventListener('change', function () {
      if (state.plan) {
        var entry = currentDeckEntry();
        if (entry.kind === 'content') {
          var sl = state.plan.slides[entry.content_idx];
          if (sl) {
            var key = String(sl.num);
            if (state.slide_overrides[key]) state.slide_overrides[key].custom_image = null;
            sl.custom_image = null;
          }
        }
      }
      applyEditorChange();
      renderEditor();
    });
    // Advanced customization drawer bindings
    document.querySelectorAll('.ui-check[data-struct]').forEach(function (chk) {
      chk.addEventListener('click', function () {
        var key = chk.getAttribute('data-struct');
        state[key] = !state[key];
        chk.setAttribute('aria-checked', String(state[key]));
        if (key === 'include_references' && $('referencesWrap')) {
          $('referencesWrap').classList.toggle('hidden', !state.include_references);
        }
        if (key === 'include_finale' && $('finaleTextWrap')) {
          $('finaleTextWrap').classList.toggle('hidden', !state.include_finale);
        }
        updateDrawerBadges();
        schedulePreview();
      });
    });
    document.querySelectorAll('.ui-check[data-chrome]').forEach(function (chk) {
      chk.addEventListener('click', function () {
        var key = chk.getAttribute('data-chrome');
        state[key] = !state[key];
        chk.setAttribute('aria-checked', String(state[key]));
        updateDrawerBadges();
        schedulePreview();
      });
    });
    if ($('chkUkPronun')) {
      $('chkUkPronun').addEventListener('click', function () {
        state.include_uk_pronunciation = !state.include_uk_pronunciation;
        this.setAttribute('aria-checked', String(state.include_uk_pronunciation));
        updateDrawerBadges();
        saveDraft();
      });
    }
    ['referencesInput', 'finaleTitleInput', 'finaleSubInput', 'customFooterInput', 'outputPrefixInput'].forEach(function (id) {
      if ($(id)) {
        $(id).addEventListener('input', function () {
          if (id === 'outputPrefixInput') {
            state.output_prefix = $(id).value;
            saveDraft();
          } else {
            schedulePreview();
          }
        });
      }
    });
    if ($('titleFontSelect')) {
      $('titleFontSelect').addEventListener('change', function () {
        state.title_font = this.value;
        updateDrawerBadges();
        schedulePreview();
      });
    }
    if ($('bodyFontSelect')) {
      $('bodyFontSelect').addEventListener('change', function () {
        state.body_font = this.value;
        updateDrawerBadges();
        schedulePreview();
      });
    }
    if ($('titleSizeRange')) {
      $('titleSizeRange').addEventListener('input', function () {
        state.title_size_pt = parseInt(this.value, 10) || 32;
        if ($('titleSizeVal')) $('titleSizeVal').textContent = state.title_size_pt + ' pt';
        if (state.plan) state.plan.title_size_pt = state.title_size_pt;
        updateDrawerBadges();
        renderStage();
        saveDraft();
      });
    }
    if ($('bodySizeRange')) {
      $('bodySizeRange').addEventListener('input', function () {
        state.body_size_pt = parseInt(this.value, 10) || 19;
        if ($('bodySizeVal')) $('bodySizeVal').textContent = state.body_size_pt + ' pt';
        if (state.plan) state.plan.body_size_pt = state.body_size_pt;
        updateDrawerBadges();
        renderStage();
        saveDraft();
      });
    }
    if ($('btnResetTypo')) {
      $('btnResetTypo').addEventListener('click', function () {
        state.title_font = '';
        state.body_font = '';
        state.title_size_pt = 32;
        state.body_size_pt = 19;
        if (state.plan) {
          state.plan.title_size_pt = 32;
          state.plan.body_size_pt = 19;
        }
        if ($('titleFontSelect')) $('titleFontSelect').value = '';
        if ($('bodyFontSelect')) $('bodyFontSelect').value = '';
        if ($('titleSizeRange')) $('titleSizeRange').value = '32';
        if ($('titleSizeVal')) $('titleSizeVal').textContent = '32 pt';
        if ($('bodySizeRange')) $('bodySizeRange').value = '19';
        if ($('bodySizeVal')) $('bodySizeVal').textContent = '19 pt';
        updateDrawerBadges();
        renderStage();
        schedulePreview();
      });
    }
    document.querySelectorAll('details.adv-drawer').forEach(function (det) {
      det.addEventListener('toggle', function () {
        if (!det.open) return;
        requestAnimationFrame(function () {
          setSegActive($('segMorphSpeed'), 'data-speed', String(state.morph_duration_ms || 1100));
          setSegActive($('segQaCount'), 'data-qacount', String(state.qa_question_count == null ? 3 : state.qa_question_count));
        });
      });
    });
    if ($('progressBarSelect')) {
      $('progressBarSelect').addEventListener('change', function () {
        state.progress_bar_style = this.value || 'auto';
        updateDrawerBadges();
        schedulePreview();
      });
    }
    if ($('segMorphSpeed')) {
      BetterUI.segmented($('segMorphSpeed'), {
        onChange: function (_, b) {
          state.morph_duration_ms = parseInt(b.getAttribute('data-speed'), 10) || 1100;
          updateDrawerBadges();
          saveDraft();
        }
      });
    }
    if ($('segQaCount')) {
      BetterUI.segmented($('segQaCount'), {
        onChange: function (_, b) {
          state.qa_question_count = parseInt(b.getAttribute('data-qacount'), 10);
          saveDraft();
        }
      });
    }
    if ($('totalMinutesRange')) {
      $('totalMinutesRange').addEventListener('input', function () {
        state.total_minutes = parseInt(this.value, 10) || 0;
        if ($('totalMinutesVal')) $('totalMinutesVal').textContent = state.total_minutes > 0 ? state.total_minutes + ' min' : 'Auto pace';
        updateDrawerBadges();
        saveDraft();
      });
    }
    if ($('editSlideLayout')) $('editSlideLayout').addEventListener('change', applyEditorChange);
    if ($('editSlidePresenter')) $('editSlidePresenter').addEventListener('change', function () {
      applyEditorChange();
      schedulePreview();
    });

    // Per-slide add / duplicate / reorder / delete toolbar
    if ($('btnAddSlide')) {
      $('btnAddSlide').addEventListener('click', function () {
        if (!state.plan || state.plan.slide_count >= 24) return;
        var nextCount = state.plan.slide_count + 1;
        state.slide_count = nextCount;
        $('slideCountRange').value = String(nextCount);
        $('slideCountVal').textContent = nextCount + ' slides';
        updateDrawerBadges();
        saveDraft();
        fetchPreview().then(function () {
          var seq = (state.plan && state.plan.deck_sequence) || [];
          var targetIdx = seq.findIndex(function (e) { return e.kind === 'content' && e.slide_num === nextCount; });
          if (targetIdx !== -1) state.previewIndex = targetIdx;
          renderStage();
          renderEditor();
        });
      });
    }
    if ($('btnDupSlide')) {
      $('btnDupSlide').addEventListener('click', function () {
        if (!state.plan || state.plan.slide_count >= 24) return;
        var entry = currentDeckEntry();
        if (entry.kind !== 'content') return;
        var sl = state.plan.slides[entry.content_idx];
        if (!sl) return;
        var nextCount = state.plan.slide_count + 1;
        state.slide_overrides[String(nextCount)] = {
          title: sl.title + ' (copy)',
          bullets: sl.bullets.slice(),
          motion_key: sl.motion_key,
          spoken: sl.spoken,
          custom_image: sl.custom_image || null,
          layout_override: sl.layout_override || '',
          presenter_override: sl.presenter_override || ''
        };
        state.slide_count = nextCount;
        $('slideCountRange').value = String(nextCount);
        $('slideCountVal').textContent = nextCount + ' slides';
        updateDrawerBadges();
        saveDraft();
        fetchPreview().then(function () {
          var seq = (state.plan && state.plan.deck_sequence) || [];
          var targetIdx = seq.findIndex(function (e) { return e.kind === 'content' && e.slide_num === nextCount; });
          if (targetIdx !== -1) state.previewIndex = targetIdx;
          renderStage();
          renderEditor();
        });
      });
    }
    if ($('btnMoveSlideUp')) {
      $('btnMoveSlideUp').addEventListener('click', function () {
        if (!state.plan) return;
        var entry = currentDeckEntry();
        if (entry.kind !== 'content' || entry.content_idx <= 0) return;
        var slA = state.plan.slides[entry.content_idx];
        var slB = state.plan.slides[entry.content_idx - 1];
        ensureSlideOverride(slA);
        ensureSlideOverride(slB);
        swapSlideOverrides(slA.num, slB.num);
        state.previewIndex = Math.max(0, state.previewIndex - 1);
        saveDraft();
        fetchPreview();
      });
    }
    if ($('btnMoveSlideDown')) {
      $('btnMoveSlideDown').addEventListener('click', function () {
        if (!state.plan) return;
        var entry = currentDeckEntry();
        if (entry.kind !== 'content' || entry.content_idx >= state.plan.slides.length - 1) return;
        var slA = state.plan.slides[entry.content_idx];
        var slB = state.plan.slides[entry.content_idx + 1];
        ensureSlideOverride(slA);
        ensureSlideOverride(slB);
        swapSlideOverrides(slA.num, slB.num);
        state.previewIndex = Math.min(state.plan.total_deck_slides - 1, state.previewIndex + 1);
        saveDraft();
        fetchPreview();
      });
    }
    if ($('btnDeleteSlide')) {
      $('btnDeleteSlide').addEventListener('click', function () {
        if (!state.plan || state.plan.slide_count <= 2) return;
        var entry = currentDeckEntry();
        if (entry.kind !== 'content') return;
        var delNum = state.plan.slides[entry.content_idx].num;
        var nextOv = {};
        Object.keys(state.slide_overrides || {}).forEach(function (k) {
          var n = parseInt(k, 10);
          if (n < delNum) nextOv[String(n)] = state.slide_overrides[k];
          else if (n > delNum) nextOv[String(n - 1)] = state.slide_overrides[k];
        });
        state.slide_overrides = nextOv;
        var nextCount = state.plan.slide_count - 1;
        state.slide_count = nextCount;
        if (entry.content_idx >= nextCount) {
          state.previewIndex = Math.max(0, state.previewIndex - 1);
        }
        $('slideCountRange').value = String(nextCount);
        $('slideCountVal').textContent = nextCount + ' slides';
        updateDrawerBadges();
        saveDraft();
        fetchPreview();
      });
    }

    $('btnResetSlide').addEventListener('click', function () {
      if (!state.plan) return;
      var entry = currentDeckEntry();
      if (entry.kind !== 'content') return;
      var sl = state.plan.slides[entry.content_idx];
      if (!sl) return;
      delete state.slide_overrides[String(sl.num)];
      saveDraft();
      fetchPreview();
    });

    // Upload dropzones
    wireDropzone($('dropzone'), $('templateFileInput'), handleTemplateUpload);
    wireDropzone($('logoDropzone'), $('logoFileInput'), handleLogoUpload);
    if ($('docDropzone') && $('docFileInput')) {
      wireDropzone($('docDropzone'), $('docFileInput'), handleDocumentImport);
    }
    if ($('slideImgDropzone') && $('slideImgFileInput')) {
      wireDropzone($('slideImgDropzone'), $('slideImgFileInput'), handleSlideImageUpload);
    }

    $('btnClearCustomTpl').addEventListener('click', function () {
      state.custom_template = null;
      state.template_key = 'colophon';
      $('customTplPill').classList.add('hidden');
      $('templateFileInput').value = '';
      renderTemplateGrid();
      schedulePreview();
    });
    $('btnClearCustomLogo').addEventListener('click', function () {
      state.custom_logo = null;
      if (state.plan) state.plan.custom_logo = null;
      $('customLogoPill').classList.add('hidden');
      $('logoFileInput').value = '';
      saveDraft();
      renderStage();
      schedulePreview();
    });

    if ($('btnOpenReviewTop')) {
      $('btnOpenReviewTop').addEventListener('click', function () { switchPreviewTab('review'); });
    }
    if ($('btnOpenReviewBottom')) {
      $('btnOpenReviewBottom').addEventListener('click', function () { switchPreviewTab('review'); });
    }
  }

  var welcomeDismissed = false;

  function setWelcomeStep(text, ready) {
    var st = $('welcomeStatus');
    var bar = $('welcomeBar');
    if (st && text) st.textContent = text;
    if (bar && ready) bar.setAttribute('data-ready', 'true');
  }

  function finishWelcomeScreen() {
    if (welcomeDismissed) return;
    welcomeDismissed = true;
    var loader = $('welcomeLoader');
    if (!loader) {
      document.body.setAttribute('data-booted', 'true');
      return;
    }
    var now = (window.performance && performance.now) ? performance.now() : Date.now();
    var start = window.__studioBootStart || now;
    var elapsed = Math.max(0, now - start);
    var minBeat = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 80 : 880;
    var wait = Math.max(0, minBeat - elapsed);

    setTimeout(function () {
      setWelcomeStep('Workspace ready', true);
      setTimeout(function () {
        loader.classList.add('is-done');
        document.body.setAttribute('data-booted', 'true');
        setTimeout(function () {
          loader.setAttribute('aria-hidden', 'true');
        }, 360);
      }, 160);
    }, wait);
  }

  function boot() {
    var savedTheme = 'dark';
    try {
      var t = localStorage.getItem(THEME_KEY);
      if (t === 'light' || t === 'dark') savedTheme = t;
    } catch (e) {}
    applyTheme(savedTheme);
    loadDraft();
    syncInputsFromState();
    updateAiButtonUi();
    refreshAiHint();
    renderMembers();
    wireControls();
    // Ensure segmented pills align after fonts/layout settle
    requestAnimationFrame(function () {
      setSegActive($('segPreset'), 'data-preset', state.preset);
      setSegActive($('segSort'), 'data-value', state.member_sort);
      setSegActive($('segScriptMode'), 'data-value', state.script_mode);
      setSegActive($('segScriptLevel'), 'data-value', state.script_level);
      setSegActive($('segVocabLevel'), 'data-value', state.vocab_level);
      setSegActive($('segSlideMediaMode'), 'data-mode', state.slideMediaMode);
    });
    fetch('/api/templates')
      .then(function (r) { return r.json(); })
      .then(function (data) {
        state.templates = data.templates || [];
        state.colorPresets = data.color_presets || [];
        state.imageStyles = data.image_styles || [];
        state.fontsList = data.fonts || [];
        state.layoutChoices = data.layout_choices || [];
        state.progressBarStyles = data.progress_bar_styles || [];
        state.motionCatalog = data.motion_catalog || {};
        populateDiagramSelect();
        populateImageStyleSelects();
        populateCustomizationSelects();
        renderTemplateGrid();
        renderColorPresets();
        updateDrawerBadges();
        setWelcomeStep('Preparing live 16:9 slide stage...', false);
        return fetchPreview();
      })
      .then(function () {
        finishWelcomeScreen();
      })
      .catch(function () {
        showError('Could not load Presentation Studio templates');
        finishWelcomeScreen();
      });
  }

  boot();
})();
