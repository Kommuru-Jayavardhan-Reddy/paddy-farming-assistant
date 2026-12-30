import React, { useState, useRef, useEffect, useLayoutEffect } from 'react';
import { predict } from '../api/client';
import { getAdvisory, askQuestion, generateReport, translateAdvisory } from '../api/client';

const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024; // 5 MB
const ALLOWED_EXTENSIONS = new Set(['jpg', 'jpeg', 'png']);
const ALLOWED_MIME_TYPES = new Set(['image/jpeg', 'image/jpg', 'image/png']);
const FERTILIZER_FALLBACK_TEXT =
  "I don't have verified fertilizer information for this disease. Please consult your local agriculture officer.";
const DEFAULT_DISCLAIMER = 'This is guidance, not a substitute for expert advice.';
const TRANSLATION_TIMEOUT_MS = 30000;
const TRANSLATION_OPTIONS = [
  { code: 'en', label: 'English', subLabel: '(Default / Original)', buttonText: 'See Translation' },
  { code: 'te', label: 'Telugu', subLabel: '(తెలుగు)', buttonText: 'Translated: తెలుగు' },
  { code: 'ta', label: 'Tamil', subLabel: '(தமிழ்)', buttonText: 'Translated: தமிழ்' },
  { code: 'hi', label: 'Hindi', subLabel: '(हिन्दी)', buttonText: 'Translated: हिन्दी' },
];

const QUICK_SUGGESTIONS = [
  {
    label: 'Common Diseases',
    question: 'What are the common paddy diseases and their key diagnostic symptoms?',
    icon: 'leaf',
  },
  {
    label: 'Fertilizer Guide',
    question: 'Which fertilizer schedule should I apply for this paddy crop?',
    icon: 'sprout',
  },
  {
    label: 'Crop Care Tips',
    question: 'How can I improve paddy crop growth and prevent diseases?',
    icon: 'care',
  },
  {
    label: 'Weather Advisory',
    question: 'How much water irrigation and moisture drainage does paddy require?',
    icon: 'weather',
  },
];

function renderSuggestionIcon(kind) {
  if (kind === 'leaf') {
    return (
      <svg className="w-3.5 h-3.5 text-[#15803d] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10z" />
        <path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12" />
      </svg>
    );
  }
  if (kind === 'sprout') {
    return (
      <svg className="w-3.5 h-3.5 text-[#15803d] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M12 20v-9" />
        <path d="M12 13c-2.5 0-4.5-1.5-4.5-4 2.5-.3 4.5 1.3 4.5 4z" />
        <path d="M12 11c2.5 0 4.5-1.5 4.5-4-2.5-.3-4.5 1.3-4.5 4z" />
      </svg>
    );
  }
  if (kind === 'care') {
    return (
      <svg className="w-3.5 h-3.5 text-[#15803d] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M12 22v-8" />
        <path d="M7 10.5C7 8 9 6 12 6c3 0 5 2 5 4.5 0 2.3-2 3.5-5 3.5s-5-1.2-5-3.5z" />
        <path d="M5 17c1.8 0 3.2.8 4 2" />
        <path d="M19 17c-1.8 0-3.2.8-4 2" />
      </svg>
    );
  }
  return (
    <svg className="w-3.5 h-3.5 text-[#15803d] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z" />
    </svg>
  );
}

function createSessionId() {
  if (typeof window !== 'undefined' && window.crypto?.randomUUID) {
    return `react_det_${window.crypto.randomUUID()}`;
  }
  return `react_det_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

function formatFileSize(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return '0 KB';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function toConfidencePercent(raw) {
  const num = Number(raw);
  if (!Number.isFinite(num) || num < 0) return 0;
  return num <= 1 ? num * 100 : num;
}

function toNormalizedConfidence(raw) {
  const num = Number(raw);
  if (!Number.isFinite(num) || num < 0) return 0;
  const norm = num > 1 ? num / 100 : num;
  return Math.min(1, Math.max(0, Number(norm.toFixed(4))));
}

function sanitizeUiError(err, fallback) {
  const msg = err?.message ? String(err.message) : '';
  if (!msg) return fallback;
  const lowered = msg.toLowerCase();
  if (
    lowered.includes('traceback') ||
    lowered.includes('syntaxerror') ||
    lowered.includes('sqlalchemy') ||
    lowered.includes('exception') ||
    msg.length > 260
  ) {
    return fallback;
  }
  return msg;
}

function renderMarkdownInline(text) {
  const parts = String(text || '').split(/(\*\*[^*\n]+?\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length >= 4) {
      return (
        <strong key={idx} className="font-semibold text-slate-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function renderMarkdownContent(rawText) {
  const lines = String(rawText || '').replace(/\r\n/g, '\n').split('\n');
  const blocks = [];
  let listItems = [];
  let listType = null; // 'ul' | 'ol' | null

  const flushList = (keySuffix) => {
    if (!listType || listItems.length === 0) {
      listItems = [];
      listType = null;
      return;
    }
    if (listType === 'ul') {
      blocks.push(
        <ul key={`ul_${keySuffix}`} className="mt-1.5 space-y-1.5 pl-4 list-disc marker:text-[#15803d]">
          {listItems.map((item, idx) => (
            <li key={idx}>{renderMarkdownInline(item)}</li>
          ))}
        </ul>
      );
    } else {
      blocks.push(
        <ol key={`ol_${keySuffix}`} className="mt-1.5 space-y-1.5 pl-5 list-decimal marker:text-[#15803d]">
          {listItems.map((item, idx) => (
            <li key={idx}>{renderMarkdownInline(item)}</li>
          ))}
        </ol>
      );
    }
    listItems = [];
    listType = null;
  };

  lines.forEach((line, idx) => {
    const trimmed = line.trim();
    if (!trimmed) {
      flushList(idx);
      return;
    }
    if (/^#{1,4}\s+/.test(trimmed)) {
      flushList(idx);
      blocks.push(
        <h5 key={`h_${idx}`} className="text-xs sm:text-sm font-bold text-[#14532d] pt-1">
          {renderMarkdownInline(trimmed.replace(/^#{1,4}\s+/, ''))}
        </h5>
      );
    } else if (/^[-*•]\s+/.test(trimmed)) {
      if (listType !== 'ul') flushList(idx);
      listType = 'ul';
      listItems.push(trimmed.replace(/^[-*•]\s+/, ''));
    } else if (/^\d+[.)]\s+/.test(trimmed)) {
      if (listType !== 'ol') flushList(idx);
      listType = 'ol';
      listItems.push(trimmed.replace(/^\d+[.)]\s+/, ''));
    } else {
      flushList(idx);
      blocks.push(
        <p key={`p_${idx}`} className="leading-relaxed">
          {renderMarkdownInline(trimmed)}
        </p>
      );
    }
  });

  flushList('end');
  return blocks;
}

function extractVerifiedFertilizerItems(advisory) {
  if (!advisory) return [];
  const entries = [];
  const seen = new Set();

  const pushUnique = (text) => {
    const cleaned = String(text || '').trim();
    if (!cleaned) return;
    const lowered = cleaned.toLowerCase();
    if (
      lowered.includes("don't have verified fertilizer") ||
      lowered.includes('not available in verified') ||
      lowered.includes('no verified fertilizer')
    ) {
      return;
    }
    if (!seen.has(lowered)) {
      seen.add(lowered);
      entries.push(cleaned);
    }
  };

  const fm = advisory.fertilizer_management;
  if (fm && typeof fm === 'object') {
    if (fm.role_and_purpose) pushUnique(fm.role_and_purpose);
    if (Array.isArray(fm.recommended_practice)) {
      fm.recommended_practice.forEach(pushUnique);
    } else if (fm.recommended_practice) {
      pushUnique(fm.recommended_practice);
    }
  }

  if (Array.isArray(advisory.nutrients)) {
    advisory.nutrients.forEach(pushUnique);
  }

  return entries;
}

export function validateFile(file) {
  if (!file) {
    return { valid: false, error: 'Please select a paddy leaf image.' };
  }
  const name = String(file.name || '');
  const ext = name.includes('.') ? name.split('.').pop().toLowerCase() : '';
  const mime = String(file.type || '').toLowerCase();

  if (!ALLOWED_EXTENSIONS.has(ext) || (mime && !ALLOWED_MIME_TYPES.has(mime))) {
    return {
      valid: false,
      error: 'Unsupported format. Please upload a JPG, JPEG, or PNG image.',
    };
  }
  if (file.size === 0) {
    return {
      valid: false,
      error: 'Selected image file is empty. Please choose another leaf photo.',
    };
  }
  if (file.size > MAX_FILE_SIZE_BYTES) {
    return {
      valid: false,
      error: `Image size (${formatFileSize(file.size)}) exceeds the 5 MB limit.`,
    };
  }
  return { valid: true, ext: ext.toUpperCase() || 'IMG' };
}

export default function DiseaseDetection({ onPredictionComplete, onReportSaved } = {}) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [analyzedPreviewUrl, setAnalyzedPreviewUrl] = useState('');
  const [smsConsent, setSmsConsent] = useState(false);
  const [smsLanguage, setSmsLanguage] = useState(() => {
    try {
      const saved = (localStorage.getItem('preferredSmsLanguage') || 'en').toLowerCase();
      return ['en', 'te', 'ta', 'hi'].includes(saved) ? saved : 'en';
    } catch {
      return 'en';
    }
  });
  const [uploadError, setUploadError] = useState('');
  const [isDragging, setIsDragging] = useState(false);

  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisError, setAnalysisError] = useState('');
  const [predictionResult, setPredictionResult] = useState(null);
  const [advisoryData, setAdvisoryData] = useState(null);
  const [advisoryWarning, setAdvisoryWarning] = useState(false);

  const [isSavingReport, setIsSavingReport] = useState(false);
  const [savedReport, setSavedReport] = useState(null);
  const [saveFeedback, setSaveFeedback] = useState('');

  const [sessionId, setSessionId] = useState(createSessionId);
  const [messages, setMessages] = useState([]);
  const [chatInput, setChatInput] = useState('');
  const [isAsking, setIsAsking] = useState(false);
  const [chatError, setChatError] = useState('');

  const [selectedLanguage, setSelectedLanguage] = useState('en');
  const [isTranslationMenuOpen, setIsTranslationMenuOpen] = useState(false);
  const [isTranslating, setIsTranslating] = useState(false);
  const [translationError, setTranslationError] = useState('');
  const [translationCache, setTranslationCache] = useState({});

  const [chatLangByMsg, setChatLangByMsg] = useState({});
  const [chatTranslationCache, setChatTranslationCache] = useState({});
  const [chatTranslatingByMsg, setChatTranslatingByMsg] = useState({});
  const [chatTranslationErrorByMsg, setChatTranslationErrorByMsg] = useState({});
  const [openChatMenu, setOpenChatMenu] = useState(null); // { id, top, left, width }

  const fileInputRef = useRef(null);
  const chatEndRef = useRef(null);
  const translationControlRef = useRef(null);
  const translationButtonRef = useRef(null);
  const translationAbortRef = useRef(null);
  const translationGenRef = useRef(0);
  const chatAbortMapRef = useRef({});
  const chatGenMapRef = useRef({});
  const chatMsgSeqRef = useRef(0);
  const openChatMenuRef = useRef(null);
  const openChatBtnRef = useRef(null);
  const sessionIdRef = useRef(sessionId);

  useLayoutEffect(() => {
    const menuEl = openChatMenuRef.current;
    const btnEl = openChatBtnRef.current;
    if (!openChatMenu || !menuEl || !btnEl) return;
    menuEl.style.top = '0px';
    menuEl.style.left = '0px';
    const fixedOrigin = menuEl.getBoundingClientRect();
    const btnRect = btnEl.getBoundingClientRect();
    const menuWidth = Math.min(208, Math.max(176, window.innerWidth - 24));
    menuEl.style.width = `${menuWidth}px`;
    const actualHeight = menuEl.offsetHeight || 168;
    const viewportLeft = Math.max(12, Math.min(btnRect.left, window.innerWidth - menuWidth - 12));
    const spaceBelow = window.innerHeight - btnRect.bottom;
    const spaceAbove = btnRect.top;
    const openUpward = spaceBelow < actualHeight + 12 && spaceAbove > spaceBelow;
    const viewportTop = openUpward
      ? Math.max(12, btnRect.top - actualHeight - 6)
      : Math.min(window.innerHeight - actualHeight - 12, btnRect.bottom + 6);
    menuEl.style.left = `${Math.round(viewportLeft - fixedOrigin.left)}px`;
    menuEl.style.top = `${Math.round(viewportTop - fixedOrigin.top)}px`;
  }, [openChatMenu]);

  useEffect(() => {
    sessionIdRef.current = sessionId;
  }, [sessionId]);

  useEffect(() => {
    return () => {
      if (previewUrl && previewUrl.startsWith('blob:')) {
        URL.revokeObjectURL(previewUrl);
      }
      if (analyzedPreviewUrl && analyzedPreviewUrl.startsWith('blob:')) {
        URL.revokeObjectURL(analyzedPreviewUrl);
      }
      if (translationAbortRef.current) {
        translationAbortRef.current.abort();
      }
      Object.values(chatAbortMapRef.current).forEach((ctrl) => {
        try {
          ctrl.abort();
        } catch {
          // Ignore abort errors
        }
      });
    };
  }, [previewUrl, analyzedPreviewUrl]);

  useEffect(() => {
    if (!isTranslationMenuOpen && !openChatMenu) return;
    const handleOutsideClick = (e) => {
      if (
        isTranslationMenuOpen &&
        translationControlRef.current &&
        !translationControlRef.current.contains(e.target)
      ) {
        setIsTranslationMenuOpen(false);
      }
      if (openChatMenu && !e.target.closest('[data-chat-translation-control="true"]')) {
        setOpenChatMenu(null);
      }
    };
    const handleEscapeKey = (e) => {
      if (e.key === 'Escape') {
        if (isTranslationMenuOpen) {
          setIsTranslationMenuOpen(false);
          translationButtonRef.current?.focus();
        }
        if (openChatMenu) {
          setOpenChatMenu(null);
        }
      }
    };
    const handleResize = () => {
      if (openChatMenu) setOpenChatMenu(null);
    };
    document.addEventListener('mousedown', handleOutsideClick);
    document.addEventListener('keydown', handleEscapeKey);
    window.addEventListener('resize', handleResize);
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
      document.removeEventListener('keydown', handleEscapeKey);
      window.removeEventListener('resize', handleResize);
    };
  }, [isTranslationMenuOpen, openChatMenu]);

  useEffect(() => {
    if (chatEndRef.current) {
      chatEndRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }, [messages, isAsking]);

  const handleFileChange = (file) => {
    if (isAnalyzing || !file) return;
    setUploadError('');
    setAnalysisError('');

    const check = validateFile(file);
    if (!check.valid) {
      setUploadError(check.error);
      if (previewUrl && previewUrl !== analyzedPreviewUrl && previewUrl.startsWith('blob:')) {
        URL.revokeObjectURL(previewUrl);
      }
      setSelectedFile(null);
      setPreviewUrl('');
      if (fileInputRef.current) fileInputRef.current.value = '';
      return;
    }

    if (previewUrl && previewUrl !== analyzedPreviewUrl && previewUrl.startsWith('blob:')) {
      URL.revokeObjectURL(previewUrl);
    }
    const objUrl = URL.createObjectURL(file);
    setSelectedFile(file);
    setPreviewUrl(objUrl);

    if (predictionResult) {
      translationGenRef.current += 1;
      if (translationAbortRef.current) {
        translationAbortRef.current.abort();
        translationAbortRef.current = null;
      }
      setIsTranslating(false);
      setIsTranslationMenuOpen(false);
      setTranslationError('');
      setSelectedLanguage('en');
    }
  };

  const resetChatTranslationState = () => {
    Object.values(chatAbortMapRef.current).forEach((ctrl) => {
      try {
        ctrl.abort();
      } catch {
        // Ignore abort errors
      }
    });
    chatAbortMapRef.current = {};
    chatGenMapRef.current = {};
    setChatLangByMsg({});
    setChatTranslationCache({});
    setChatTranslatingByMsg({});
    setChatTranslationErrorByMsg({});
    setOpenChatMenu(null);
  };

  const resetTranslationState = () => {
    translationGenRef.current += 1;
    if (translationAbortRef.current) {
      translationAbortRef.current.abort();
      translationAbortRef.current = null;
    }
    setIsTranslating(false);
    setIsTranslationMenuOpen(false);
    setTranslationError('');
    setSelectedLanguage('en');
    setTranslationCache({});
  };

  const handleAnalyze = async () => {
    if (isAnalyzing) return;
    const check = validateFile(selectedFile);
    if (!check.valid) {
      setUploadError(check.error);
      return;
    }

    resetTranslationState();
    resetChatTranslationState();
    setIsAnalyzing(true);
    setUploadError('');
    setAnalysisError('');
    setPredictionResult(null);
    setAdvisoryData(null);
    setAdvisoryWarning(false);
    setSavedReport(null);
    setSaveFeedback('');

    // Rotate chat session so old disease chat history does not leak to new leaf
    const freshSessionId = createSessionId();
    setSessionId(freshSessionId);
    setMessages([]);
    setChatError('');

    const localPreview = previewUrl;

    try {
      const result = await predict({
        image: selectedFile,
        sms_consent: smsConsent,
        language: smsConsent ? smsLanguage : 'en',
      });
      const detectedDisease = result.disease || result.predicted_class || 'Unknown';
      const normalizedPrediction = { ...result, disease: detectedDisease };

      if (analyzedPreviewUrl && analyzedPreviewUrl !== localPreview && analyzedPreviewUrl.startsWith('blob:')) {
        URL.revokeObjectURL(analyzedPreviewUrl);
      }
      setAnalyzedPreviewUrl(localPreview);

      let adv = null;
      let advFailed = false;
      try {
        adv = await getAdvisory({
          disease: detectedDisease,
          confidence: toNormalizedConfidence(result.confidence),
          session_id: freshSessionId,
          prediction_id: result.prediction_id ?? null,
        });
      } catch {
        advFailed = true;
      }

      setPredictionResult(normalizedPrediction);
      setAdvisoryData(adv);
      setAdvisoryWarning(advFailed);

      if (typeof onPredictionComplete === 'function') {
        onPredictionComplete(normalizedPrediction);
      }
      window.dispatchEvent(new CustomEvent('prediction:created', { detail: normalizedPrediction }));
    } catch (err) {
      setAnalysisError(
        sanitizeUiError(
          err,
          'Could not analyze the leaf image. Please upload a clear JPG, JPEG, or PNG leaf photo.'
        )
      );
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleReset = () => {
    if (isAnalyzing) return;
    resetTranslationState();
    resetChatTranslationState();
    if (previewUrl && previewUrl.startsWith('blob:')) URL.revokeObjectURL(previewUrl);
    if (analyzedPreviewUrl && analyzedPreviewUrl !== previewUrl && analyzedPreviewUrl.startsWith('blob:')) {
      URL.revokeObjectURL(analyzedPreviewUrl);
    }
    setSelectedFile(null);
    setPreviewUrl('');
    setAnalyzedPreviewUrl('');
    setSmsConsent(false);
    setUploadError('');
    setAnalysisError('');
    setPredictionResult(null);
    setAdvisoryData(null);
    setAdvisoryWarning(false);
    setSavedReport(null);
    setSaveFeedback('');
    setSessionId(createSessionId());
    setMessages([]);
    setChatInput('');
    setChatError('');
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleSaveReport = async () => {
    if (isSavingReport) return;
    if (!predictionResult?.prediction_id) {
      setSaveFeedback('No prediction ID available to save.');
      return;
    }
    if (savedReport) {
      setSaveFeedback(`Report #${savedReport.id || predictionResult.prediction_id} already saved.`);
      return;
    }

    setIsSavingReport(true);
    setSaveFeedback('');
    try {
      const rep = await generateReport(String(predictionResult.prediction_id), {
        fileFormat: 'pdf',
        forceRegenerate: false,
      });
      setSavedReport(rep);
      setSaveFeedback(`Saved to Reports (${rep.report_name || `Report #${rep.id}`}).`);
      if (typeof onReportSaved === 'function') {
        onReportSaved(rep);
      }
      window.dispatchEvent(new CustomEvent('report:saved', { detail: rep }));
      if (typeof window.refreshReportsDashboard === 'function') {
        window.refreshReportsDashboard();
      }
    } catch (err) {
      setSaveFeedback(sanitizeUiError(err, 'Unable to save report right now. Please try again.'));
    } finally {
      setIsSavingReport(false);
    }
  };

  const handleAskQuestion = async (rawQuestion) => {
    const q = String(rawQuestion ?? chatInput).trim();
    if (!q || isAsking) return;

    const reqSession = sessionId;
    setChatError('');
    setChatInput('');
    setMessages((prev) => [
      ...prev,
      { id: `${Date.now()}_u`, role: 'user', text: q, time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) },
    ]);
    setIsAsking(true);

    try {
      const resp = await askQuestion({
        question: q,
        disease: predictionResult?.disease || null,
        confidence: predictionResult ? toNormalizedConfidence(predictionResult.confidence) : null,
        session_id: reqSession,
      });
      if (reqSession !== sessionIdRef.current) return;

      chatMsgSeqRef.current += 1;
      const msgId = `chat_${chatMsgSeqRef.current}_a`;
      const answerText =
        resp.answer ||
        'I do not have verified information for this question. Please consult a local agriculture officer.';
      setChatTranslationCache((prev) => ({
        ...prev,
        [msgId]: { en: answerText },
      }));
      setMessages((prev) => [
        ...prev,
        {
          id: msgId,
          role: 'assistant',
          text: answerText,
          sources: Array.isArray(resp.sources) ? resp.sources : [],
          disclaimer: resp.disclaimer || DEFAULT_DISCLAIMER,
          time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    } catch (err) {
      if (reqSession !== sessionId) return;
      setChatError(
        sanitizeUiError(
          err,
          'Could not get an answer from the AI assistant right now. Please try again.'
        )
      );
    } finally {
      setIsAsking(false);
    }
  };

  const displayDisease =
    advisoryData?.disease_name || predictionResult?.disease || '';
  const confidencePct = predictionResult ? toConfidencePercent(predictionResult.confidence) : 0;
  const isHealthy = Boolean(
    predictionResult?.is_healthy || String(displayDisease).trim().toLowerCase() === 'normal'
  );
  const isLowConfidence = Boolean(predictionResult?.low_confidence || (predictionResult && confidencePct < 75));
  const top3List = Array.isArray(predictionResult?.top3) && predictionResult.top3.length > 0
    ? predictionResult.top3
    : Array.isArray(advisoryData?.top_3_predictions)
    ? advisoryData.top_3_predictions
    : [];
  const fertilizerItems = extractVerifiedFertilizerItems(advisoryData);

  const originalStatusLabel = isHealthy
    ? 'Healthy Leaf Detected'
    : isLowConfidence
    ? 'Low Confidence Detection'
    : 'Disease Detected';
  const originalSummaryText =
    advisoryData?.summary ||
    (advisoryWarning
      ? 'Verified disease summary is temporarily unavailable. Ask our AI assistant below.'
      : isHealthy
      ? 'Healthy rice leaf detected with no clear disease lesions.'
      : 'Verified disease summary was not returned for this class. Please consult your local agriculture officer.');
  const originalWarningText = isLowConfidence
    ? advisoryData?.warning ||
      predictionResult?.note ||
      'Confidence is below the high-certainty threshold. Please retake a clear photo or verify with an agriculture officer.'
    : null;
  const originalFertilizerDisplayItems =
    fertilizerItems.length > 0 ? fertilizerItems : [FERTILIZER_FALLBACK_TEXT];

  const activeTranslation = selectedLanguage === 'en' ? null : translationCache[selectedLanguage] || null;
  const shownDiseaseName = activeTranslation?.disease_name || displayDisease;
  const shownStatusLabel = activeTranslation?.status_label || originalStatusLabel;
  const shownCausalOrganism = activeTranslation?.causal_organism || advisoryData?.causal_organism || '';
  const shownSummaryText = activeTranslation?.summary || originalSummaryText;
  const shownWarningText = activeTranslation?.warning || originalWarningText;
  const shownFertilizerItems =
    activeTranslation?.fertilizer_items && activeTranslation.fertilizer_items.length > 0
      ? activeTranslation.fertilizer_items
      : fertilizerItems;
  const shownDiseaseHeading = activeTranslation?.headings?.disease_info || 'Disease Information';
  const shownFertilizerHeading =
    activeTranslation?.headings?.fertilizer_recommendation || 'Fertilizer Recommendation';
  const shownCausalPrefix = activeTranslation?.headings?.causal_organism_prefix || 'Causal Organism';
  const activeLangMeta =
    TRANSLATION_OPTIONS.find((opt) => opt.code === selectedLanguage) || TRANSLATION_OPTIONS[0];

  const handleSelectLanguage = async (targetCode) => {
    if (isTranslating || !predictionResult) return;
    setIsTranslationMenuOpen(false);
    setTranslationError('');

    if (targetCode === selectedLanguage) return;

    if (targetCode === 'en') {
      setSelectedLanguage('en');
      return;
    }

    if (translationCache[targetCode]) {
      setSelectedLanguage(targetCode);
      return;
    }

    const genId = translationGenRef.current;
    const controller = new AbortController();
    translationAbortRef.current = controller;
    setIsTranslating(true);

    try {
      const translated = await translateAdvisory(
        {
          target_language: targetCode,
          prediction_id: predictionResult.prediction_id ? String(predictionResult.prediction_id) : null,
          disease_name: displayDisease,
          status_label: originalStatusLabel,
          causal_organism: advisoryData?.causal_organism || null,
          summary: originalSummaryText,
          warning: originalWarningText,
          fertilizer_items: originalFertilizerDisplayItems,
          headings: {
            disease_info: 'Disease Information',
            fertilizer_recommendation: 'Fertilizer Recommendation',
            causal_organism_prefix: 'Causal Organism',
          },
        },
        undefined,
        TRANSLATION_TIMEOUT_MS,
        controller.signal
      );

      if (genId !== translationGenRef.current) return;
      setTranslationCache((prev) => ({ ...prev, [targetCode]: translated }));
      setSelectedLanguage(targetCode);
    } catch (err) {
      if (genId !== translationGenRef.current || err?.name === 'AbortError') return;
      setSelectedLanguage('en');
      setTranslationError('Translation unavailable right now. Showing original English.');
    } finally {
      if (translationAbortRef.current === controller) {
        translationAbortRef.current = null;
      }
      if (genId === translationGenRef.current) {
        setIsTranslating(false);
      }
    }
  };

  const handleToggleChatTranslationMenu = (msgId, e) => {
    e.stopPropagation();
    if (chatTranslatingByMsg[msgId]) return;
    if (openChatMenu?.id === msgId) {
      openChatBtnRef.current = null;
      setOpenChatMenu(null);
      return;
    }
    openChatBtnRef.current = e.currentTarget;
    setIsTranslationMenuOpen(false);
    setOpenChatMenu({ id: msgId, top: 0, left: 0, width: 208 });
  };

  const handleSelectChatMessageLanguage = async (msg, targetCode) => {
    if (!msg || chatTranslatingByMsg[msg.id]) return;
    setOpenChatMenu(null);
    setChatTranslationErrorByMsg((prev) => ({ ...prev, [msg.id]: '' }));

    const currentLang = chatLangByMsg[msg.id] || 'en';
    if (targetCode === currentLang) return;

    if (targetCode === 'en') {
      setChatLangByMsg((prev) => ({ ...prev, [msg.id]: 'en' }));
      return;
    }

    const msgCache = chatTranslationCache[msg.id] || {};
    if (msgCache[targetCode]) {
      setChatLangByMsg((prev) => ({ ...prev, [msg.id]: targetCode }));
      return;
    }

    const nextGen = (chatGenMapRef.current[msg.id] || 0) + 1;
    chatGenMapRef.current[msg.id] = nextGen;
    const reqSession = sessionIdRef.current;
    const controller = new AbortController();
    chatAbortMapRef.current[msg.id] = controller;
    setChatTranslatingByMsg((prev) => ({ ...prev, [msg.id]: targetCode }));

    try {
      const data = await translateAdvisory(
        {
          target_language: targetCode,
          message_id: msg.id,
          prediction_id: predictionResult?.prediction_id ? String(predictionResult.prediction_id) : null,
          text: msg.text,
        },
        undefined,
        TRANSLATION_TIMEOUT_MS,
        controller.signal
      );

      if (reqSession !== sessionIdRef.current || chatGenMapRef.current[msg.id] !== nextGen) return;
      const translated = String(data.translated_text || data.text || '').trim();
      if (!translated) throw new Error('Empty translation response received.');

      setChatTranslationCache((prev) => ({
        ...prev,
        [msg.id]: { ...(prev[msg.id] || { en: msg.text }), [targetCode]: translated },
      }));
      setChatLangByMsg((prev) => ({ ...prev, [msg.id]: targetCode }));
    } catch (err) {
      if (
        reqSession !== sessionIdRef.current ||
        chatGenMapRef.current[msg.id] !== nextGen ||
        err?.name === 'AbortError'
      ) {
        return;
      }
      setChatLangByMsg((prev) => ({ ...prev, [msg.id]: 'en' }));
      setChatTranslationErrorByMsg((prev) => ({
        ...prev,
        [msg.id]: 'Translation unavailable right now. Showing original English.',
      }));
    } finally {
      if (chatAbortMapRef.current[msg.id] === controller) {
        delete chatAbortMapRef.current[msg.id];
      }
      if (reqSession === sessionIdRef.current && chatGenMapRef.current[msg.id] === nextGen) {
        setChatTranslatingByMsg((prev) => {
          const next = { ...prev };
          delete next[msg.id];
          return next;
        });
      }
    }
  };

  return (
    <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-5">
      {/* Header Banner */}
      <div className="rounded-2xl border border-emerald-200/80 bg-gradient-to-r from-[#eef7f0] via-[#f4faf5] to-[#e6f3ea] px-5 py-4 shadow-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="h-12 w-12 shrink-0 rounded-xl bg-white border border-emerald-200 flex items-center justify-center shadow-xs text-emerald-700">
            <svg className="w-7 h-7" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 21c-4.5-3.2-7-6.8-7-10.5C5 6.4 8.1 3 12 3s7 3.4 7 7.5c0 3.7-2.5 7.3-7 10.5z" />
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 15V7" />
            </svg>
          </div>
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-slate-900 tracking-tight">
              Paddy Disease Detection &amp; AI Advisory
            </h1>
            <p className="text-xs sm:text-sm text-slate-600">
              Upload a rice leaf image, get disease details and ask your questions
            </p>
          </div>
        </div>
        <div className="inline-flex items-center gap-2 self-start sm:self-center rounded-full bg-emerald-700 px-4 py-2 text-white shadow-xs">
          <span className="text-xs font-semibold leading-tight">
            Smart Farming
            <br />
            <span className="font-normal text-emerald-100">Better Tomorrow</span>
          </span>
        </div>
      </div>

      {/* Main 2-Column Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left: Upload Leaf Image */}
        <div className="lg:col-span-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
          <div className="flex items-start gap-3">
            <div className="h-9 w-9 shrink-0 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 flex items-center justify-center">
              <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M12 4v12m0-12l-4 4m4-4l4 4" />
              </svg>
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">Upload Leaf Image</h2>
              <p className="text-xs text-slate-500">Upload a clear image of a rice leaf for disease detection.</p>
            </div>
          </div>

          <input
            ref={fileInputRef}
            type="file"
            accept=".jpg,.jpeg,.png,image/jpeg,image/png"
            className="hidden"
            onChange={(e) => handleFileChange(e.target.files?.[0])}
          />

          <div
            role="button"
            tabIndex={0}
            onClick={() => fileInputRef.current?.click()}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                fileInputRef.current?.click();
              }
            }}
            onDragEnter={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={(e) => {
              e.preventDefault();
              setIsDragging(false);
            }}
            onDrop={(e) => {
              e.preventDefault();
              setIsDragging(false);
              handleFileChange(e.dataTransfer?.files?.[0]);
            }}
            className={`cursor-pointer rounded-xl border-2 border-dashed p-5 text-center transition-colors ${
              isDragging
                ? 'border-emerald-500 bg-emerald-50/70'
                : 'border-emerald-300 bg-[#f7fbf8] hover:border-emerald-500'
            }`}
          >
            <div className="mx-auto mb-3 h-10 w-10 rounded-lg bg-emerald-100/80 text-emerald-700 flex items-center justify-center">
              <svg className="w-6 h-6" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
                <rect x="3" y="5" width="18" height="14" rx="2" />
                <circle cx="8.5" cy="10" r="1.5" />
                <path strokeLinecap="round" strokeLinejoin="round" d="M21 16l-5-5-4 4-2-2-4 4" />
              </svg>
            </div>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                fileInputRef.current?.click();
              }}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-700 hover:bg-emerald-800 px-4 py-2 text-sm font-semibold text-white shadow-xs"
            >
              Browse Files
            </button>
            <p className="mt-2 text-xs text-slate-600">or drag and drop here</p>
            <p className="mt-1 text-[11px] text-slate-500">Supported formats: JPG, JPEG, PNG | Max size: 5 MB</p>
          </div>

          {uploadError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 font-medium">
              {uploadError}
            </div>
          )}

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-800">Selected Image</span>
              {selectedFile && (
                <span className="text-xs font-semibold text-emerald-700">{formatFileSize(selectedFile.size)}</span>
              )}
            </div>

            {!previewUrl ? (
              <div className="rounded-xl border border-slate-200 bg-slate-50 py-8 px-4 text-center">
                <p className="text-xs text-slate-500">No leaf photo selected yet.</p>
              </div>
            ) : (
              <div className="space-y-2">
                <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-100 aspect-[16/10]">
                  <img
                    src={previewUrl}
                    alt="Selected paddy leaf preview"
                    className="h-full w-full object-cover"
                  />
                </div>
                <div className="flex items-center justify-between gap-2 text-xs text-slate-600">
                  <span className="truncate font-medium">{selectedFile?.name}</span>
                  <div className="flex shrink-0 items-center gap-2">
                    <button
                      type="button"
                      onClick={() => fileInputRef.current?.click()}
                      className="text-emerald-700 hover:underline font-medium"
                    >
                      Replace
                    </button>
                    <button
                      type="button"
                      onClick={handleReset}
                      className="text-slate-500 hover:text-red-600 font-medium"
                    >
                      Remove
                    </button>
                  </div>
                </div>
              </div>
            )}
          </div>

          <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-2.5 space-y-2">
            <label className="flex items-start gap-2.5 cursor-pointer">
              <input
                id="checkbox-sms-consent"
                type="checkbox"
                checked={smsConsent}
                disabled={isAnalyzing}
                onChange={(e) => setSmsConsent(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-slate-300 text-emerald-700 focus:ring-emerald-600"
              />
              <span className="text-xs text-slate-700 leading-snug">
                Send prediction result to my registered mobile number via SMS.
              </span>
            </label>
            {smsConsent && (
              <div className="pl-6 flex items-center gap-2">
                <label htmlFor="select-sms-language-react" className="text-[11px] font-semibold text-slate-600 whitespace-nowrap">
                  SMS Language:
                </label>
                <select
                  id="select-sms-language-react"
                  value={smsLanguage}
                  disabled={isAnalyzing}
                  onChange={(e) => {
                    const val = e.target.value;
                    setSmsLanguage(val);
                    try { localStorage.setItem('preferredSmsLanguage', val); } catch {}
                  }}
                  className="flex-1 text-xs font-medium text-emerald-900 bg-white border border-emerald-200 rounded-lg px-2 py-1 outline-none focus:ring-2 focus:ring-emerald-500"
                >
                  <option value="en">English</option>
                  <option value="te">Telugu (తెలుగు)</option>
                  <option value="ta">Tamil (தமிழ்)</option>
                  <option value="hi">Hindi (हिन्दी)</option>
                </select>
              </div>
            )}
          </div>

          <button
            type="button"
            disabled={!selectedFile || isAnalyzing}
            onClick={handleAnalyze}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 disabled:bg-slate-300 disabled:text-slate-500 px-4 py-3 text-sm font-semibold text-white shadow-xs transition-colors"
          >
            {isAnalyzing ? 'Analyzing Leaf...' : 'Analyze Image'}
          </button>
        </div>

        {/* Right: Diagnosis Workspace + Ask Our AI Assistant */}
        <div className="lg:col-span-8 space-y-5">
          {/* Top Card: Diagnosis Workspace */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
              <div className="flex items-center gap-3">
                <div className="h-9 w-9 shrink-0 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 flex items-center justify-center">
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M4 19V9m6 10V5m6 14v-7m4 7v-4" />
                  </svg>
                </div>
                <div>
                  <h2 className="text-base font-bold text-slate-900">Diagnosis Workspace</h2>
                  <p className="text-xs text-slate-500">Your analysis results will appear here</p>
                </div>
              </div>

              {predictionResult && !isAnalyzing && (
                <div ref={translationControlRef} className="relative ml-auto shrink-0">
                  <button
                    ref={translationButtonRef}
                    type="button"
                    disabled={isTranslating}
                    aria-haspopup="menu"
                    aria-expanded={isTranslationMenuOpen}
                    onClick={() => !isTranslating && setIsTranslationMenuOpen((prev) => !prev)}
                    className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold shadow-2xs transition-colors ${
                      selectedLanguage !== 'en'
                        ? 'border-emerald-400 bg-emerald-50 text-emerald-800'
                        : 'border-emerald-200 bg-[#f4fbf6] hover:bg-emerald-50 text-emerald-700'
                    } disabled:opacity-70`}
                  >
                    {isTranslating ? (
                      <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-emerald-300 border-t-emerald-700" />
                    ) : (
                      <svg className="w-4 h-4 shrink-0" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" d="M3 5h12M9 3v2m1.048 9.5A18.022 18.022 0 016.412 9m6.088 9h7M11 21l5-10 5 10M12.751 5C11.783 10.77 8.07 15.61 3 18.129" />
                      </svg>
                    )}
                    <span>{isTranslating ? 'Translating...' : activeLangMeta.buttonText}</span>
                    <svg className="w-3.5 h-3.5 opacity-75" fill="none" stroke="currentColor" strokeWidth="2.2" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
                    </svg>
                  </button>

                  {isTranslationMenuOpen && (
                    <div
                      role="menu"
                      className="absolute right-0 mt-1.5 w-52 max-w-[calc(100vw-3rem)] rounded-xl border border-emerald-200 bg-white shadow-lg py-1.5 z-30"
                    >
                      {TRANSLATION_OPTIONS.map((opt) => {
                        const isActive = opt.code === selectedLanguage;
                        return (
                          <button
                            key={opt.code}
                            type="button"
                            role="menuitemradio"
                            aria-checked={isActive}
                            disabled={isTranslating}
                            onClick={() => handleSelectLanguage(opt.code)}
                            className={`w-full flex items-center justify-between px-3.5 py-2 text-left text-xs transition-colors ${
                              isActive
                                ? 'bg-emerald-50/80 font-semibold text-emerald-800'
                                : 'font-medium text-slate-700 hover:bg-emerald-50/60'
                            }`}
                          >
                            <span>
                              {opt.label}{' '}
                              <span className="text-[11px] font-normal text-slate-500">{opt.subLabel}</span>
                            </span>
                            {isActive && <span className="text-emerald-700">✓</span>}
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}
            </div>

            {!isAnalyzing && !analysisError && !predictionResult && (
              <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 py-10 px-6 text-center space-y-2">
                <p className="text-sm font-semibold text-slate-800">No Leaf Analyzed Yet</p>
                <p className="text-xs text-slate-500 max-w-md mx-auto">
                  Select or drop a rice leaf photo on the left panel, then click{' '}
                  <span className="font-semibold text-emerald-700">Analyze Image</span> to inspect model confidence, Top 3 predictions, verified disease summary, and fertilizer guidance.
                </p>
              </div>
            )}

            {isAnalyzing && (
              <div className="rounded-xl border border-emerald-100 bg-emerald-50/40 py-10 px-6 text-center space-y-2">
                <div className="mx-auto h-8 w-8 animate-spin rounded-full border-4 border-emerald-200 border-t-emerald-700" />
                <p className="text-sm font-semibold text-slate-800">Analyzing Rice Leaf Image...</p>
                <p className="text-xs text-slate-500">Running EfficientNet-B4 detection and fetching verified advisory.</p>
              </div>
            )}

            {analysisError && !isAnalyzing && (
              <div className="rounded-xl border border-red-200 bg-red-50/70 p-4 space-y-2">
                <p className="text-sm font-semibold text-red-800">Unable to Analyze Image</p>
                <p className="text-xs text-red-700">{analysisError}</p>
                <button
                  type="button"
                  onClick={handleAnalyze}
                  className="rounded-lg bg-red-600 hover:bg-red-700 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  Retry Analysis
                </button>
              </div>
            )}

            {predictionResult && !isAnalyzing && (
              <div className="space-y-4">
                <div className="rounded-xl border border-emerald-200/80 bg-[#edf7ef] p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                  <div className="flex items-center gap-3.5 min-w-0">
                    {analyzedPreviewUrl && (
                      <img
                        src={analyzedPreviewUrl}
                        alt={displayDisease}
                        className="h-14 w-14 shrink-0 rounded-full object-cover border-2 border-white shadow-xs"
                      />
                    )}
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-emerald-800">
                        {shownStatusLabel}
                      </p>
                      <h3 className="text-xl font-bold text-slate-900 break-words">{shownDiseaseName}</h3>
                      {selectedLanguage !== 'en' && displayDisease && shownDiseaseName !== displayDisease && (
                        <p className="text-xs font-medium text-slate-500 mt-0.5 break-words">
                          Original: {displayDisease}
                        </p>
                      )}
                      <p className="text-sm font-medium text-slate-700">
                        Confidence:{' '}
                        <span className="font-bold text-emerald-700">{confidencePct.toFixed(1)}%</span>
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-col sm:items-end gap-1">
                    <span className="inline-flex items-center rounded-full bg-white/90 border border-emerald-200 px-3 py-1 text-xs font-semibold text-emerald-800">
                      {isHealthy ? 'Healthy Paddy Crop' : 'Healthy Crop Care Starts with Awareness'}
                    </span>
                    {predictionResult.prediction_id && (
                      <span className="text-[11px] text-slate-500">
                        Prediction #{predictionResult.prediction_id}
                      </span>
                    )}
                  </div>
                </div>

                {isLowConfidence && (
                  <div className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
                    {shownWarningText}
                  </div>
                )}

                {/* Top 3 Predictions */}
                <div className="space-y-2">
                  <div className="flex items-center gap-2">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700">
                      Top 3 Predictions
                    </h4>
                    <span className="sr-only">Top 3 Model Candidate Probabilities</span>
                  </div>
                  <div className="space-y-2">
                    {top3List.slice(0, 3).map((item, idx) => {
                      const itemDisease = item.disease || item.class || item.name || 'Unknown';
                      const rawProb = item.probability ?? item.confidence ?? item.score ?? 0;
                      const pct = Math.min(100, Math.max(0, toConfidencePercent(rawProb)));
                      return (
                        <div
                          key={`${itemDisease}_${idx}`}
                          className="flex items-center gap-3 rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2"
                        >
                          <span
                            className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                              idx === 0 ? 'bg-emerald-700 text-white' : 'bg-slate-200 text-slate-700'
                            }`}
                          >
                            {idx + 1}
                          </span>
                          <div className="min-w-0 flex-1 grid grid-cols-1 sm:grid-cols-[minmax(0,170px)_1fr] items-center gap-2">
                            <span className="truncate text-sm font-semibold text-slate-800">
                              {itemDisease}
                            </span>
                            <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
                              <div
                                className={`h-full rounded-full ${
                                  idx === 0 ? 'bg-emerald-700' : 'bg-slate-400'
                                }`}
                                style={{ width: `${pct.toFixed(1)}%` }}
                              />
                            </div>
                          </div>
                          <span className="w-14 shrink-0 text-right text-sm font-bold text-slate-800 tabular-nums">
                            {pct.toFixed(1)}%
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {isTranslating && (
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 px-3.5 py-2 text-xs font-medium text-emerald-800 flex items-center gap-2">
                    <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-emerald-300 border-t-emerald-700" />
                    <span>Translating advisory content...</span>
                  </div>
                )}

                {translationError && (
                  <div
                    role="alert"
                    className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs font-medium text-amber-900 flex items-center justify-between gap-2"
                  >
                    <span>{translationError}</span>
                    <button
                      type="button"
                      onClick={() => setTranslationError('')}
                      className="text-amber-700 hover:text-amber-900 font-bold px-1.5"
                      aria-label="Dismiss translation notice"
                    >
                      &times;
                    </button>
                  </div>
                )}

                {/* Disease Information & Fertilizer Recommendation ONLY */}
                <div className={`grid grid-cols-1 md:grid-cols-2 gap-3.5 transition-opacity duration-200 ${isTranslating ? 'opacity-65' : ''}`}>
                  <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 space-y-1.5 min-w-0">
                    <h4 className="text-sm font-bold text-slate-900">
                      {shownDiseaseHeading}
                      <span className="sr-only">Diagnostic Symptoms</span>
                    </h4>
                    {shownCausalOrganism && (
                      <p className="text-xs font-semibold text-emerald-800 break-words">
                        {shownCausalPrefix}: {shownCausalOrganism}
                      </p>
                    )}
                    <p className="text-sm text-slate-700 leading-relaxed break-words">
                      {shownSummaryText}
                    </p>
                  </div>

                  <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 space-y-1.5 min-w-0">
                    <h4 className="text-sm font-bold text-slate-900">
                      {shownFertilizerHeading}
                      <span className="sr-only">Agronomic Management Advice</span>
                    </h4>
                    {shownFertilizerItems.length === 0 ? (
                      <p className="text-sm text-slate-700 leading-relaxed break-words">
                        {FERTILIZER_FALLBACK_TEXT}
                      </p>
                    ) : (
                      <ul className="space-y-1 text-sm text-slate-700 leading-relaxed">
                        {shownFertilizerItems.map((item, i) => (
                          <li key={i} className="flex items-start gap-2">
                            <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-600" />
                            <span className="min-w-0 break-words">{item}</span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>

                {saveFeedback && (
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs font-medium text-emerald-800">
                    {saveFeedback}
                  </div>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
                  <button
                    type="button"
                    disabled={isSavingReport || Boolean(savedReport)}
                    onClick={handleSaveReport}
                    className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 disabled:opacity-60 px-4 py-2.5 text-sm font-semibold text-slate-800"
                  >
                    {savedReport
                      ? 'Saved to Reports'
                      : isSavingReport
                      ? 'Saving Report...'
                      : 'Save to Reports'}
                  </button>
                  <button
                    type="button"
                    onClick={handleReset}
                    className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 px-4 py-2.5 text-sm font-semibold text-white"
                  >
                    Detect Another Leaf
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Bottom Card: Ask Our AI Assistant */}
          <div className="paddy-chat-card overflow-hidden rounded-2xl border border-emerald-200/90 bg-white shadow-sm">
            {/* Dark Green Gradient Header */}
            <div className="paddy-chat-header px-5 py-4 flex items-center justify-between gap-3">
              <svg aria-hidden="true" viewBox="0 0 600 90" preserveAspectRatio="none" className="pointer-events-none select-none absolute bottom-0 left-0 w-full h-6 text-white/10">
                <path fill="currentColor" d="M0,45 C140,85 260,10 430,55 C515,76 565,30 600,40 L600,90 L0,90 Z" />
              </svg>
              <div className="relative z-10 flex items-center gap-3.5 min-w-0">
                <div className="w-11 h-11 rounded-full bg-white text-[#15803d] flex items-center justify-center shrink-0 shadow-sm ring-2 ring-emerald-200/70" aria-hidden="true">
                  <svg className="w-6 h-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
                    <path d="M12 15.2V10.5" />
                    <path d="M12 12c-1.8 0-3-1.1-3-2.7 1.7-.2 3 .9 3 2.7z" />
                    <path d="M12 11.5c1.8 0 3-1.1 3-2.7-1.7-.2-3 .9-3 2.7z" />
                  </svg>
                </div>
                <div className="min-w-0">
                  <h2 className="text-base sm:text-lg font-bold text-white tracking-tight">Ask Our AI Assistant</h2>
                  <p className="text-xs text-emerald-50/90 mt-0.5 leading-snug">
                    Get answers about this disease, fertilizers, pesticides, and farming tips
                  </p>
                </div>
              </div>
              <div
                className="relative z-10 w-10 h-10 rounded-full bg-white/95 border border-emerald-200/90 shadow-xs flex items-center justify-center shrink-0"
                title="Paddy Crop Advisory"
                aria-label="Paddy Crop Advisory emblem"
              >
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                  <path d="M12 20V8" stroke="#15803d" strokeWidth="1.9" strokeLinecap="round" />
                  <path d="M12 16c-3.2 0-5.5-2.1-5.5-5.3 3-.3 5.5 1.8 5.5 5.3z" fill="#22c55e" fillOpacity="0.22" stroke="#15803d" strokeWidth="1.7" strokeLinejoin="round" />
                  <path d="M12 13.5c3.2 0 5.5-2.1 5.5-5.3-3-.3-5.5 1.8-5.5 5.3z" fill="#16a34a" fillOpacity="0.22" stroke="#15803d" strokeWidth="1.7" strokeLinejoin="round" />
                  <ellipse cx="12" cy="5.5" rx="2" ry="2.6" fill="#eab308" />
                </svg>
              </div>
            </div>

            <div className="bg-[#f2faf4] border-b border-emerald-100 px-4 sm:px-5 py-2.5 text-xs text-emerald-900/80 flex flex-wrap items-center justify-between gap-2">
              <span className="font-medium">
                {predictionResult
                  ? `Linked diagnosis: ${displayDisease} (${confidencePct.toFixed(1)}%)`
                  : 'Upload and analyze a leaf to link a diagnosis, or ask general paddy farming questions.'}
              </span>
              {predictionResult && (
                <span className="rounded-md bg-emerald-100/90 px-2 py-0.5 text-[11px] font-semibold text-emerald-800 border border-emerald-200">
                  Context: {displayDisease}
                </span>
              )}
            </div>

            {/* Agricultural Backdrop Stage */}
            <div className="paddy-chat-stage">
              <div className="relative overflow-hidden">
                <svg aria-hidden="true" viewBox="0 0 260 190" fill="none" className="pointer-events-none select-none absolute bottom-0 left-0 w-44 sm:w-56 h-auto z-0 opacity-90">
                  <path d="M0 190 C55 148 130 158 225 190 Z" fill="#bbf7d0" fillOpacity="0.72" />
                  <path d="M18 190 C16 150 8 118 0 92 C14 114 26 146 32 190 Z" fill="#4ade80" fillOpacity="0.45" />
                  <path d="M28 188 C32 135 20 88 8 44" stroke="#16a34a" strokeOpacity="0.62" strokeWidth="2.5" strokeLinecap="round" />
                  <path d="M48 188 C58 128 74 78 106 34" stroke="#15803d" strokeOpacity="0.68" strokeWidth="2.7" strokeLinecap="round" />
                  <path d="M62 188 C82 142 108 108 142 82" stroke="#22c55e" strokeOpacity="0.58" strokeWidth="2.3" strokeLinecap="round" />
                  <ellipse cx="105" cy="36" rx="4.8" ry="2.7" transform="rotate(-38 105 36)" fill="#eab308" fillOpacity="0.82" />
                  <ellipse cx="97" cy="45" rx="4.8" ry="2.7" transform="rotate(-30 97 45)" fill="#eab308" fillOpacity="0.78" />
                  <ellipse cx="111" cy="47" rx="4.8" ry="2.7" transform="rotate(-48 111 47)" fill="#facc15" fillOpacity="0.85" />
                </svg>
                <svg aria-hidden="true" viewBox="0 0 220 170" fill="none" className="pointer-events-none select-none absolute bottom-0 right-0 w-36 sm:w-48 h-auto z-0 opacity-90">
                  <path d="M35 170 C102 138 165 144 220 170 Z" fill="#bbf7d0" fillOpacity="0.68" />
                  <path d="M188 168 C178 122 158 80 126 48" stroke="#15803d" strokeOpacity="0.62" strokeWidth="2.5" strokeLinecap="round" />
                  <path d="M166 168 C152 132 132 104 102 86" stroke="#16a34a" strokeOpacity="0.56" strokeWidth="2.2" strokeLinecap="round" />
                  <ellipse cx="127" cy="49" rx="4.5" ry="2.5" transform="rotate(36 127 49)" fill="#eab308" fillOpacity="0.8" />
                  <ellipse cx="136" cy="58" rx="4.5" ry="2.5" transform="rotate(30 136 58)" fill="#facc15" fillOpacity="0.78" />
                </svg>

                <div
                  onScroll={() => openChatMenu && setOpenChatMenu(null)}
                  className="relative z-10 min-h-[235px] max-h-[450px] overflow-y-auto px-4 sm:px-5 pt-4 pb-7 space-y-3.5 paddy-chat-scroll"
                >
                {messages.length === 0 && !isAsking && (
                  <div className="mx-auto max-w-md rounded-2xl border border-emerald-200/80 bg-white/88 backdrop-blur-xs px-5 py-6 text-center text-xs text-slate-600 shadow-2xs space-y-1.5">
                    <div className="mx-auto w-9 h-9 rounded-full bg-emerald-100 text-[#15803d] flex items-center justify-center border border-emerald-200" aria-hidden="true">
                      <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10z" />
                        <path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12" />
                      </svg>
                    </div>
                    <p className="font-semibold text-slate-800">
                      Ask about paddy diseases, fertilizer schedules, crop care, or spraying.
                    </p>
                    <p className="text-[11px] text-slate-500">
                      Select a quick topic below or type your question for verified paddy agronomy guidance.
                    </p>
                  </div>
                )}

                {messages.map((msg) => {
                  if (msg.role === 'user') {
                    return (
                      <div key={msg.id} className="flex items-start justify-end gap-2.5">
                        <div className="max-w-[85%] rounded-2xl rounded-tr-sm border border-emerald-200/90 bg-[#dcfce7] px-4 py-2.5 shadow-2xs">
                          <p className="text-[13.5px] sm:text-sm text-slate-800 whitespace-pre-wrap break-words leading-relaxed">{msg.text}</p>
                          <div className="mt-1 flex items-center justify-end gap-1 text-[11px] font-medium text-[#15803d]/90">
                            <span className="tabular-nums">{msg.time}</span>
                            <span>✓✓</span>
                          </div>
                        </div>
                        <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#15803d] text-white shadow-xs ring-2 ring-white" aria-hidden="true">
                          <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                          </svg>
                        </div>
                      </div>
                    );
                  }

                  const msgLang = chatLangByMsg[msg.id] || 'en';
                  const msgTranslatingLang = chatTranslatingByMsg[msg.id];
                  const isMsgTranslating = Boolean(msgTranslatingLang);
                  const msgErr = chatTranslationErrorByMsg[msg.id] || '';
                  const msgDisplayedText =
                    msgLang === 'en'
                      ? msg.text
                      : chatTranslationCache[msg.id]?.[msgLang] || msg.text;
                  const msgLangMeta =
                    TRANSLATION_OPTIONS.find((opt) => opt.code === msgLang) || TRANSLATION_OPTIONS[0];
                  const isMenuOpen = openChatMenu?.id === msg.id;

                  return (
                    <div key={msg.id} className="flex items-start gap-2.5">
                      <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#22c55e] to-[#15803d] text-white shadow-xs ring-2 ring-white" aria-hidden="true">
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" viewBox="0 0 24 24">
                          <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10z" />
                          <path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12" />
                        </svg>
                      </div>
                      <div className="max-w-[88%] min-w-0 rounded-2xl rounded-tl-sm border border-emerald-200/80 bg-white/95 px-4 py-3 text-sm text-slate-800 shadow-sm space-y-2">
                        <div className={`paddy-chat-markdown text-[13.5px] sm:text-sm text-slate-800 space-y-1.5 break-words transition-opacity duration-200 ${isMsgTranslating ? 'opacity-65' : ''}`}>
                          {renderMarkdownContent(msgDisplayedText)}
                        </div>
                        {msg.sources?.length > 0 && (
                          <div className="flex flex-wrap gap-1.5 pt-2 border-t border-emerald-100">
                            {msg.sources.slice(0, 3).map((src, sIdx) => (
                              <span
                                key={sIdx}
                                style={{ overflowWrap: 'anywhere' }}
                                className="max-w-full rounded-md bg-emerald-50/70 px-1.5 py-0.5 text-[11px] font-medium text-emerald-900 border border-emerald-200/80"
                              >
                                {src}
                              </span>
                            ))}
                          </div>
                        )}
                        {isMsgTranslating && (
                          <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50/70 px-2.5 py-1.5 text-[11px] font-medium text-[#15803d]">
                            <span className="h-3 w-3 animate-spin rounded-full border-2 border-emerald-300 border-t-emerald-700" />
                            <span>
                              Translating to{' '}
                              {TRANSLATION_OPTIONS.find((o) => o.code === msgTranslatingLang)?.label || ''}...
                            </span>
                          </div>
                        )}
                        {msgErr && (
                          <div
                            role="alert"
                            className="flex items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] font-medium text-amber-900"
                          >
                            <span>{msgErr}</span>
                            <button
                              type="button"
                              onClick={() =>
                                setChatTranslationErrorByMsg((prev) => ({ ...prev, [msg.id]: '' }))
                              }
                              className="text-amber-700 hover:text-amber-900 font-bold px-1"
                              aria-label="Dismiss translation notice"
                            >
                              &times;
                            </button>
                          </div>
                        )}
                        <div className="pt-2 border-t border-emerald-100 space-y-1.5">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div data-chat-translation-control="true" className="relative inline-block">
                              <button
                                type="button"
                                aria-haspopup="menu"
                                aria-expanded={isMenuOpen}
                                disabled={isMsgTranslating}
                                onClick={(e) => handleToggleChatTranslationMenu(msg.id, e)}
                                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition-colors disabled:opacity-70 disabled:cursor-wait ${
                                  msgLang !== 'en'
                                    ? 'border-emerald-400 bg-emerald-50 text-emerald-900'
                                    : 'border-emerald-200 bg-white hover:bg-emerald-50 text-emerald-800'
                                }`}
                              >
                                {isMsgTranslating ? (
                                  <span className="h-3 w-3 animate-spin rounded-full border-2 border-emerald-300 border-t-emerald-700" />
                                ) : (
                                  <svg className="w-3.5 h-3.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 5h12M9 3v2m1.048 9.5A18.022 18.022 0 016.412 9m6.088 9h7M11 21l5-10 5 10M12.751 5C11.783 10.77 8.07 15.61 3 18.129" />
                                  </svg>
                                )}
                                <span>{isMsgTranslating ? 'Translating...' : msgLangMeta.buttonText}</span>
                                <span className="text-[10px] opacity-75">▾</span>
                              </button>
                              {isMenuOpen && openChatMenu && (
                                <div
                                  ref={openChatMenuRef}
                                  role="menu"
                                  style={{
                                    top: `${openChatMenu.top}px`,
                                    left: `${openChatMenu.left}px`,
                                    width: `${openChatMenu.width}px`,
                                  }}
                                  className="fixed rounded-xl border border-emerald-200 bg-white shadow-lg py-1.5 z-50"
                                >
                                  {TRANSLATION_OPTIONS.map((opt) => {
                                    const isActive = opt.code === msgLang;
                                    return (
                                      <button
                                        key={opt.code}
                                        type="button"
                                        role="menuitemradio"
                                        aria-checked={isActive}
                                        disabled={isMsgTranslating}
                                        onClick={() => handleSelectChatMessageLanguage(msg, opt.code)}
                                        className={`w-full flex items-center justify-between px-3.5 py-2 text-left text-xs transition-colors ${
                                          isActive
                                            ? 'bg-emerald-50/80 font-semibold text-emerald-800'
                                            : 'font-medium text-slate-700 hover:bg-emerald-50/70'
                                        }`}
                                      >
                                        <span>
                                          {opt.label}{' '}
                                          <span className="text-[11px] font-normal text-slate-500">{opt.subLabel}</span>
                                        </span>
                                        {isActive && <span className="text-emerald-700">✓</span>}
                                      </button>
                                    );
                                  })}
                                </div>
                              )}
                            </div>
                            <span className="text-[11px] text-slate-500 tabular-nums">{msg.time}</span>
                          </div>
                          <p className="text-[11px] text-slate-500 italic">{msg.disclaimer || DEFAULT_DISCLAIMER}</p>
                        </div>
                      </div>
                    </div>
                  );
                })}

                {isAsking && (
                  <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-white/95 px-3.5 py-2 text-xs text-[#14532d] font-medium shadow-2xs w-fit">
                    <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-emerald-300 border-t-emerald-700" />
                    <span>Preparing verified agricultural guidance...</span>
                  </div>
                )}
                <div ref={chatEndRef} />
              </div>

                {chatError && (
                  <div className="relative z-10 mx-4 sm:mx-5 mb-2 rounded-xl border border-red-200 bg-red-50/95 px-3.5 py-2 text-xs text-red-700 shadow-2xs">
                    {chatError}
                  </div>
                )}
              </div>

              {/* Quick Suggestions & Input Dock */}
              <div className="paddy-chat-dock relative z-10 border-t border-emerald-200/75 px-4 sm:px-5 pt-3 pb-4 space-y-3">
                <div className="flex flex-wrap items-center gap-2">
                  {QUICK_SUGGESTIONS.map((item) => (
                    <button
                      key={item.label}
                      type="button"
                      disabled={isAsking}
                      onClick={() => handleAskQuestion(item.question)}
                      className="inline-flex items-center gap-1.5 rounded-full border border-emerald-300/80 bg-white hover:bg-emerald-50 disabled:opacity-60 px-3 py-1.5 text-xs font-semibold text-[#14532d] shadow-2xs transition-all cursor-pointer"
                    >
                      {renderSuggestionIcon(item.icon)}
                      <span>{item.label}</span>
                    </button>
                  ))}
                </div>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleAskQuestion(chatInput);
                  }}
                  className="flex items-center gap-2.5 min-w-0"
                >
                  <div className="flex items-center gap-2.5 flex-1 min-w-0 bg-white border border-emerald-200/90 focus-within:border-[#15803d] focus-within:ring-2 focus-within:ring-emerald-600/20 rounded-full px-2.5 py-1.5 shadow-sm transition-all">
                    <button
                      type="button"
                      title="Attach / select rice leaf image"
                      aria-label="Attach rice leaf image"
                      onClick={() => fileInputRef.current?.click()}
                      className="w-8 h-8 rounded-full bg-slate-100 hover:bg-emerald-50 text-slate-500 hover:text-[#15803d] flex items-center justify-center shrink-0 transition-colors cursor-pointer"
                    >
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15.172 7l-6.586 6.586a2 2 0 102.828 2.828l6.414-6.586a4 4 0 00-5.656-5.656l-6.415 6.585a6 6 0 108.486 8.486L20.5 13" />
                      </svg>
                    </button>
                    <input
                      type="text"
                      value={chatInput}
                      onChange={(e) => setChatInput(e.target.value)}
                      placeholder="Type your question about paddy disease..."
                      className="min-w-0 flex-1 pr-2 py-1 text-xs sm:text-sm text-slate-800 placeholder-slate-400 bg-transparent focus:outline-none"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={isAsking || !chatInput.trim()}
                    aria-label="Send question"
                    className="w-11 h-11 shrink-0 rounded-full bg-gradient-to-br from-[#16a34a] to-[#15803d] hover:from-[#15803d] hover:to-[#166534] disabled:from-slate-300 disabled:to-slate-300 text-white flex items-center justify-center shadow-sm transition-all cursor-pointer"
                  >
                    <svg className="w-4 h-4 transform rotate-45 -translate-x-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2" d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
                    </svg>
                  </button>
                </form>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
