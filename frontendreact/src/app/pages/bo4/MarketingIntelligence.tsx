import { Sparkles, Image as ImageIcon, Users, CheckCircle2, Globe, FileText, Mail, Copy, Loader2, Wand2, SendHorizonal, ChevronDown, UserCheck, Paperclip, Trash2 } from 'lucide-react';
import { useState, useEffect, useRef } from 'react';

const campaignTargets = ['Doctor', 'Pharmacist', 'Specialist', 'Hospital Administrator'];
const languages = ['English', 'French', 'Arabic'];
const tones = ['Professionnel & inspirant', 'Chaleureux & bienveillant', 'Dynamique & motivant'];
const langMap: Record<string, string> = { English: 'english', French: 'français', Arabic: 'العربية' };
const langFlag: Record<string, string> = { English: '🇬🇧', French: '🇫🇷', Arabic: '🇸🇦' };
const langLabel: Record<string, string> = { English: 'English', French: 'Français', Arabic: 'عربي' };
const MAX_ATTACHMENT_SIZE = 10 * 1024 * 1024;
const ALLOWED_ATTACHMENT_MIME_TYPES = new Set(['application/pdf', 'image/png', 'image/jpeg']);

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  const units = ['KB', 'MB', 'GB'];
  let size = bytes / 1024;
  let unitIndex = 0;
  while (size >= 1024 && unitIndex < units.length - 1) {
    size /= 1024;
    unitIndex += 1;
  }
  return `${size.toFixed(size >= 10 ? 0 : 1)} ${units[unitIndex]}`;
}

// ✅ Use relative path → Vite proxy forwards to Express :3001
const API_BASE = "/api/bo4";

// ── Safe fetch: reads body as text first, then parses JSON ──────────────────
async function safeFetch(url: string, options: RequestInit) {
  let res: Response;
  try {
    res = await fetch(url, options);
  } catch (networkErr: any) {
    throw new Error(`Réseau inaccessible — le serveur Express est-il démarré ? (${networkErr.message})`);
  }

  const text = await res.text();

  if (!text || text.trim() === "") {
    throw new Error(`Réponse vide du serveur (HTTP ${res.status})`);
  }

  let data: any;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error(`Réponse non-JSON: ${text.slice(0, 200)}`);
  }

  if (!res.ok || data.success === false) {
    throw new Error(data.error || `Erreur serveur (HTTP ${res.status})`);
  }

  return data;
}

export function MarketingIntelligence() {
  const [selectedTarget, setSelectedTarget]     = useState('Doctor');
  const [selectedLanguage, setSelectedLanguage] = useState('French');
  const [selectedTone, setSelectedTone]         = useState(tones[0]);
  const [activeTab, setActiveTab]               = useState<'caption' | 'email'>('caption');

  const [productName, setProductName]           = useState('');
  const [generatedCaption, setGeneratedCaption] = useState('');
  const [captionLoading, setCaptionLoading]     = useState(false);
  const [captionError, setCaptionError]         = useState('');
  const [captionCopied, setCaptionCopied]       = useState(false);
  const [nlpLoading, setNlpLoading]             = useState(false);
  const [nlpSuccess, setNlpSuccess]             = useState(false);
  const [nlpError, setNlpError]                 = useState('');

  const [emailProduct, setEmailProduct]         = useState('');
  const [doctorEmail, setDoctorEmail]           = useState('');
  const [generatedEmail, setGeneratedEmail]     = useState('');
  const [emailLoading, setEmailLoading]         = useState(false);
  const [emailError, setEmailError]             = useState('');
  const [emailCopied, setEmailCopied]           = useState(false);
  const [emailNlpLoading, setEmailNlpLoading]   = useState(false);
  const [emailNlpSuccess, setEmailNlpSuccess]   = useState(false);
  const [emailNlpError, setEmailNlpError]       = useState('');
  const [sendLoading, setSendLoading]           = useState(false);
  const [sendSuccess, setSendSuccess]           = useState(false);
  const [sendSuccessMessage, setSendSuccessMessage] = useState('Email envoyé avec succès');
  const [sendError, setSendError]               = useState('');
  const [attachments, setAttachments]           = useState<File[]>([]);
  const [attachmentError, setAttachmentError]   = useState('');
  const attachmentInputRef = useRef<HTMLInputElement | null>(null);

  // ── Doctor selector from MongoDB ─────────────────────────────────────────
  const [specialties, setSpecialties]           = useState<string[]>([]);
  const [selectedSpecialty, setSelectedSpecialty] = useState('');
  const [doctors, setDoctors]                   = useState<{name:string,email:string,specialty:string}[]>([]);
  const [selectedDoctors, setSelectedDoctors]   = useState<string[]>([]); // CC emails
  const [doctorsLoading, setDoctorsLoading]     = useState(false);

  // Load specialties on mount
  useEffect(() => {
    fetch('/api/doctors/specialties')
      .then(r => r.json())
      .then(d => { if (d.success) setSpecialties(d.specialties); })
      .catch(() => {});
  }, []);

  // Load doctors when specialty changes
  useEffect(() => {
    if (!selectedSpecialty) { setDoctors([]); setSelectedDoctors([]); return; }
    setDoctorsLoading(true);
    fetch(`/api/doctors?specialty=${encodeURIComponent(selectedSpecialty)}`)
      .then(r => r.json())
      .then(d => { if (d.success) setDoctors(d.doctors); setSelectedDoctors([]); })
      .catch(() => {})
      .finally(() => setDoctorsLoading(false));
  }, [selectedSpecialty]);

  const toggleDoctor = (email: string) => {
    setSelectedDoctors(prev =>
      prev.includes(email) ? prev.filter(e => e !== email) : [...prev, email]
    );
  };

  const emailSubject = emailProduct.trim() ? `Présentation produit ${emailProduct.trim()}` : '';

  const validateAndAddAttachments = (files: FileList | null) => {
    if (!files || files.length === 0) return;

    const acceptedFiles: File[] = [];
    const problems: string[] = [];

    Array.from(files).forEach((file) => {
      const normalizedType = (file.type || '').toLowerCase();
      const normalizedName = file.name.toLowerCase();
      const extensionAllowed = /\.(pdf|png|jpe?g)$/i.test(normalizedName);
      const mimeAllowed = ALLOWED_ATTACHMENT_MIME_TYPES.has(normalizedType);

      if (!extensionAllowed || (!mimeAllowed && normalizedType)) {
        problems.push(`${file.name} : format non supporté`);
        return;
      }

      if (file.size > MAX_ATTACHMENT_SIZE) {
        problems.push(`${file.name} : taille supérieure à 10 MB`);
        return;
      }

      acceptedFiles.push(file);
    });

    if (acceptedFiles.length > 0) {
      setAttachments((prev) => [...prev, ...acceptedFiles]);
    }

    setAttachmentError(problems.join(' • '));
  };

  const handleAttachmentChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    validateAndAddAttachments(event.target.files);
    event.target.value = '';
  };

  const removeAttachment = (indexToRemove: number) => {
    setAttachments((prev) => prev.filter((_, index) => index !== indexToRemove));
    setAttachmentError('');
  };

  const handleGenerateCaption = async () => {
    if (!productName.trim()) return;
    setCaptionLoading(true); setCaptionError(''); setGeneratedCaption('');
    try {
      const data = await safeFetch(`${API_BASE}/caption`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          product:  productName.trim(),
          target:   selectedTarget,
          language: langMap[selectedLanguage] || 'français',
          tone:     selectedTone,
        }),
      });
      setGeneratedCaption(data.caption);
    } catch (e: any) {
      setCaptionError(e.message);
    } finally {
      setCaptionLoading(false);
    }
  };

  const handleImproveCaption = async () => {
    if (!generatedCaption.trim()) return;
    setNlpLoading(true); setNlpError(''); setNlpSuccess(false);
    try {
      const data = await safeFetch(`${API_BASE}/improve`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ caption: generatedCaption.trim(), language: langMap[selectedLanguage] || 'français' }),
      });
      setGeneratedCaption(data.caption); setNlpSuccess(true);
      setTimeout(() => setNlpSuccess(false), 3000);
    } catch (e: any) { setNlpError(e.message); }
    finally { setNlpLoading(false); }
  };

  const handleGenerateEmail = async () => {
    if (!emailProduct.trim()) return;
    setEmailLoading(true); setEmailError(''); setGeneratedEmail('');
    setSendSuccess(false); setSendError('');
    try {
      const data = await safeFetch(`${API_BASE}/email`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          product:     emailProduct.trim(),
          target:      selectedTarget,
          language:    langMap[selectedLanguage] || 'français',
          doctorEmail: '',
        }),
      });
      setGeneratedEmail(data.emailContent);
    } catch (e: any) {
      setEmailError(e.message);
    } finally {
      setEmailLoading(false);
    }
  };

  const handleImproveEmail = async () => {
    if (!generatedEmail.trim()) return;
    setEmailNlpLoading(true); setEmailNlpError(''); setEmailNlpSuccess(false);
    try {
      const data = await safeFetch(`${API_BASE}/improve`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ caption: generatedEmail.trim(), language: langMap[selectedLanguage] || 'français' }),
      });
      setGeneratedEmail(data.caption); setEmailNlpSuccess(true);
      setTimeout(() => setEmailNlpSuccess(false), 3000);
    } catch (e: any) { setEmailNlpError(e.message); }
    finally { setEmailNlpLoading(false); }
  };

  // ── Envoi réel déclenché par le bouton Send Email ──────────────────────────
  const handleSendEmail = async () => {
    const primaryEmail = doctorEmail.trim();
    const ccEmails     = selectedDoctors.filter(e => e && e !== primaryEmail);

    if (!primaryEmail) { setSendError("Veuillez saisir l'adresse email principale dans To."); return; }
    if (!emailSubject.trim()) { setSendError("Le sujet est vide."); return; }
    if (!generatedEmail.trim()) { setSendError("Veuillez d'abord générer ou rédiger le contenu de l'email."); return; }

    const formData = new FormData();
    formData.append('to', primaryEmail);
    formData.append('subject', emailSubject);
    formData.append('body', generatedEmail.trim());
    formData.append('cc', JSON.stringify(ccEmails));
    attachments.forEach((file) => formData.append('attachments', file));

    console.log("[EMAIL_SEND] payload", {
      to: primaryEmail,
      cc: ccEmails,
      subject: emailSubject,
      body: generatedEmail.trim(),
      attachments: attachments.map((file) => file.name),
    });

    setSendLoading(true); setSendError(''); setSendSuccess(false);
    try {
      const data = await safeFetch(`/api/marketing/send-email`, {
        method: 'POST',
        body: formData,
      });
      setSendSuccessMessage(attachments.length > 0 ? 'Email envoyé avec pièces jointes' : 'Email envoyé avec succès');
      setSendSuccess(true);
      setTimeout(() => setSendSuccess(false), 5000);
      if (data?.message) {
        console.log("[EMAIL_SEND] response", data);
      }
      setAttachments([]);
      setAttachmentError('');
      if (attachmentInputRef.current) {
        attachmentInputRef.current.value = '';
      }
    } catch (e: any) { setSendError(e.message); }
    finally { setSendLoading(false); }
  };

  const copyText = async (text: string, setCopied: (v: boolean) => void) => {
    try { await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 2000); } catch {}
  };

  const inputCls = "w-full px-4 py-3 rounded-lg border border-[#20AA99]/30 bg-[#F4FBFF] text-[#2F748E] placeholder-[#2F748E]/40 focus:outline-none focus:border-[#20AA99] focus:ring-2 focus:ring-[#20AA99]/20 transition-all";
  const textareaCls = "w-full px-4 py-3 rounded-lg border border-[#20AA99]/30 bg-[#F4FBFF] text-[#2F748E] focus:outline-none focus:border-[#20AA99] focus:ring-2 focus:ring-[#20AA99]/20 transition-all resize-y text-sm leading-relaxed";
  const btnPrimary = "flex-1 px-6 py-3 rounded-lg bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white font-medium shadow-lg hover:shadow-xl transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2";
  const btnSecondary = "px-4 py-3 rounded-lg border border-[#20AA99]/20 text-[#2F748E] hover:bg-[#F4FBFF] transition-colors flex items-center gap-2 text-sm";
  const btnNlp = "px-4 py-3 rounded-lg bg-gradient-to-r from-[#8ABFA3] to-[#20AA99] text-white font-medium shadow hover:shadow-md transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2 text-sm";
  const btnSend = "px-4 py-3 rounded-lg bg-gradient-to-r from-[#2F748E] to-[#1a5570] text-white font-medium shadow-lg hover:shadow-xl transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2 text-sm";
  const card = "bg-white/80 backdrop-blur-xl rounded-2xl p-6 border border-[#20AA99]/10 shadow-lg";

  return (
    <div className="space-y-6">
      <div className={card}>
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold text-[#2F748E] mb-2">Marketing Intelligence Mode</h1>
            <p className="text-[#20AA99] font-medium">AVA – Your AI Content Advisor</p>
          </div>
          <div className="px-4 py-2 rounded-lg bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white flex items-center gap-2">
            <Sparkles className="w-5 h-5" /><span className="font-medium">AI-Powered</span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* LEFT */}
        <div className="lg:col-span-1 space-y-6">
          <div className="bg-gradient-to-br from-[#2F748E] via-[#20AA99] to-[#8ABFA3] rounded-2xl p-1 shadow-lg">
            <div className="bg-white/80 backdrop-blur-xl rounded-xl p-6">
              <div className="text-center mb-4">
                <div className="w-32 h-32 mx-auto rounded-full bg-gradient-to-br from-[#20AA99] to-[#2F748E] flex items-center justify-center shadow-xl relative overflow-hidden ring-4 ring-white/20">
                  <div className="absolute inset-0 bg-[#20AA99]/20 blur-2xl animate-pulse" />
                  <span className="text-white text-4xl font-bold relative z-10">AVA</span>
                </div>
                <p className="text-[#2F748E] font-semibold mt-3">AVA Content Advisor</p>
                <p className="text-[#20AA99] text-xs">Marketing AI Expert</p>
              </div>
              <div className="relative bg-[#F4FBFF] rounded-lg p-4 border border-[#20AA99]/20">
                <div className="absolute -top-2 left-1/2 -translate-x-1/2 w-0 h-0 border-l-8 border-r-8 border-b-8 border-transparent border-b-[#F4FBFF]" />
                <p className="text-sm text-[#2F748E]">"I'll help you create compliant, engaging marketing content for your target audience."</p>
              </div>
            </div>
          </div>

          <div className={card}>
            <div className="flex items-center gap-2 mb-4"><Users className="w-5 h-5 text-[#20AA99]" /><h3 className="text-lg font-semibold text-[#2F748E]">Campaign Target</h3></div>
            <div className="space-y-2">
              {campaignTargets.map(t => (
                <button key={t} onClick={() => setSelectedTarget(t)} className={`w-full p-3 rounded-lg text-left transition-all font-medium ${selectedTarget===t?'bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white shadow-lg':'bg-[#F4FBFF] text-[#2F748E] hover:bg-white'}`}>{t}</button>
              ))}
            </div>
          </div>

          <div className={card}>
            <div className="flex items-center gap-2 mb-4"><Globe className="w-5 h-5 text-[#20AA99]" /><h3 className="text-lg font-semibold text-[#2F748E]">Language</h3></div>
            <div className="space-y-2">
              {languages.map(l => (
                <button key={l} onClick={() => setSelectedLanguage(l)} className={`w-full p-3 rounded-lg text-left transition-all font-medium ${selectedLanguage===l?'bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white shadow-lg':'bg-[#F4FBFF] text-[#2F748E] hover:bg-white'}`}>{langFlag[l]} {langLabel[l]}</button>
              ))}
            </div>
          </div>

          {activeTab === 'caption' && (
            <div className={card}>
              <div className="flex items-center gap-2 mb-4"><Sparkles className="w-5 h-5 text-[#20AA99]" /><h3 className="text-lg font-semibold text-[#2F748E]">Tone</h3></div>
              <div className="space-y-2">
                {tones.map(t => (
                  <button key={t} onClick={() => setSelectedTone(t)} className={`w-full p-3 rounded-lg text-left transition-all text-sm font-medium ${selectedTone===t?'bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white shadow-lg':'bg-[#F4FBFF] text-[#2F748E] hover:bg-white'}`}>{t}</button>
                ))}
              </div>
            </div>
          )}

          <div className={card}>
            <div className="flex items-center gap-3 p-4 rounded-lg bg-[#8ABFA3]/10 border border-[#8ABFA3]/30">
              <CheckCircle2 className="w-8 h-8 text-[#8ABFA3]" />
              <div><p className="text-sm font-semibold text-[#2F748E]">Compliance Validated</p><p className="text-xs text-[#2F748E]/70">All content meets regulatory standards</p></div>
            </div>
          </div>
        </div>

        {/* RIGHT */}
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-white/80 backdrop-blur-xl rounded-2xl p-2 border border-[#20AA99]/10 shadow-lg flex gap-2">
            <button onClick={() => setActiveTab('caption')} className={`flex-1 flex items-center justify-center gap-2 py-3 rounded-xl font-medium transition-all ${activeTab==='caption'?'bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white shadow-lg':'text-[#2F748E] hover:bg-[#F4FBFF]'}`}>
              <FileText className="w-4 h-4" /> Instagram Caption
            </button>
            <button onClick={() => setActiveTab('email')} className={`flex-1 flex items-center justify-center gap-2 py-3 rounded-xl font-medium transition-all ${activeTab==='email'?'bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white shadow-lg':'text-[#2F748E] hover:bg-[#F4FBFF]'}`}>
              <Mail className="w-4 h-4" /> Email Marketing
            </button>
          </div>

          {activeTab === 'caption' && (
            <div className={card}>
              <div className="flex items-center gap-2 mb-4"><FileText className="w-5 h-5 text-[#20AA99]" /><h3 className="text-lg font-semibold text-[#2F748E]">AI-Generated Caption</h3></div>
              <div className="mb-4">
                <label className="block text-sm font-medium text-[#2F748E] mb-2">Product Name</label>
                <input type="text" value={productName} onChange={e=>setProductName(e.target.value)} placeholder="Enter product name..." onKeyDown={e=>e.key==='Enter'&&handleGenerateCaption()} className={inputCls} />
              </div>
              {captionError && (
              <div className={`mb-4 p-3 rounded-lg text-sm break-all border ${
                captionError.includes('introuvable') || captionError.toLowerCase().includes('not found')
                  ? 'bg-amber-50 border-amber-300 text-amber-700'
                  : 'bg-red-50 border-red-200 text-red-600'
              }`}>
                {captionError.includes('introuvable') || captionError.toLowerCase().includes('not found') ? '⚠️' : '❌'} {captionError}
              </div>
            )}
              {nlpSuccess && <div className="mb-3 p-3 rounded-lg text-sm border bg-green-50 border-green-200 text-green-700 flex items-center gap-2"><CheckCircle2 className="w-4 h-4"/>Orthographe corrigée !</div>}
              {nlpError && <div className="mb-3 p-3 rounded-lg text-sm border bg-red-50 border-red-200 text-red-600">❌ {nlpError}</div>}
              {generatedCaption
                ? <>
                    <div className="flex justify-between items-center mb-1">
                      <label className="text-xs font-medium text-[#2F748E]">Caption <span className="text-[#20AA99]">(éditable)</span></label>
                      <span className="text-xs text-[#2F748E]/40">{generatedCaption.length} chars</span>
                    </div>
                    <textarea value={generatedCaption} onChange={e=>setGeneratedCaption(e.target.value)} rows={10} className={`${textareaCls} mb-4`}/>
                  </>
                : <div className="p-8 rounded-lg bg-[#F4FBFF] border border-[#20AA99]/20 mb-4 text-center min-h-[120px] flex flex-col items-center justify-center"><Sparkles className="w-12 h-12 mx-auto text-[#20AA99]/40 mb-3" /><p className="text-[#2F748E]/60">Enter a product name and click "Generate Caption"</p></div>
              }
              <div className="flex flex-wrap gap-3">
                <button onClick={handleGenerateCaption} disabled={captionLoading||!productName.trim()} className={btnPrimary}>
                  {captionLoading?<><Loader2 className="w-4 h-4 animate-spin"/>Generating...</>:<><Sparkles className="w-4 h-4"/>Generate Caption</>}
                </button>
                {generatedCaption&&<button onClick={handleImproveCaption} disabled={nlpLoading} className={btnNlp}>{nlpLoading?<><Loader2 className="w-4 h-4 animate-spin"/>Correcting...</>:<><Wand2 className="w-4 h-4"/>Autocorrect</>}</button>}
                {generatedCaption&&<button onClick={()=>copyText(generatedCaption,setCaptionCopied)} className={btnSecondary}><Copy className="w-4 h-4"/>{captionCopied?'Copied!':'Copy'}</button>}
              </div>
            </div>
          )}

          {activeTab === 'email' && (
            <div className={card}>
              <div className="flex items-center gap-2 mb-4"><Mail className="w-5 h-5 text-[#20AA99]" /><h3 className="text-lg font-semibold text-[#2F748E]">Email Marketing</h3></div>
              <div className="space-y-4 mb-4">

                {/* Product */}
                <div>
                  <label className="block text-sm font-medium text-[#2F748E] mb-2">Product Name</label>
                  <input type="text" value={emailProduct} onChange={e=>setEmailProduct(e.target.value)} placeholder="Enter product name..." className={inputCls}/>
                </div>

                {/* Specialty selector */}
                <div>
                  <label className="block text-sm font-medium text-[#2F748E] mb-2">
                    <UserCheck className="w-4 h-4 inline mr-1 text-[#20AA99]" />
                    Filter by Specialty
                  </label>
                  <div className="relative">
                    <select
                      value={selectedSpecialty}
                      onChange={e => setSelectedSpecialty(e.target.value)}
                      className={`${inputCls} appearance-none pr-10`}
                    >
                      <option value="">-- Select specialty --</option>
                      {specialties.map(s => <option key={s} value={s}>{s}</option>)}
                    </select>
                    <ChevronDown className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[#2F748E]/40 pointer-events-none" />
                  </div>
                </div>

                {/* Doctor list with checkboxes */}
                {selectedSpecialty && (
                  <div>
                    <label className="block text-sm font-medium text-[#2F748E] mb-2">
                      Select Recipients
                      {selectedDoctors.length > 0 && (
                        <span className="ml-2 text-xs bg-[#20AA99]/20 text-[#20AA99] px-2 py-0.5 rounded-full">{selectedDoctors.length} selected</span>
                      )}
                    </label>
                    {doctorsLoading ? (
                      <div className="flex items-center gap-2 text-sm text-[#2F748E]/60 p-3">
                        <Loader2 className="w-4 h-4 animate-spin text-[#20AA99]" /> Loading doctors...
                      </div>
                    ) : doctors.length === 0 ? (
                      <p className="text-sm text-[#2F748E]/50 p-3 bg-[#F4FBFF] rounded-lg">No doctors found for this specialty.</p>
                    ) : (
                      <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                        {/* Select all */}
                        <label className="flex items-center gap-3 p-2 rounded-lg hover:bg-[#F4FBFF] cursor-pointer border border-[#20AA99]/20">
                          <input
                            type="checkbox"
                            checked={selectedDoctors.length === doctors.length && doctors.length > 0}
                            onChange={() => setSelectedDoctors(
                              selectedDoctors.length === doctors.length ? [] : doctors.map(d => d.email)
                            )}
                            className="w-4 h-4 accent-[#20AA99]"
                          />
                          <span className="text-xs font-semibold text-[#20AA99]">Select All ({doctors.length})</span>
                        </label>
                        {/* Individual doctors */}
                        {doctors.map(doc => (
                          <label key={doc.email} className={`flex items-center gap-3 p-2.5 rounded-lg cursor-pointer border transition-all ${selectedDoctors.includes(doc.email)?'bg-[#20AA99]/10 border-[#20AA99]/40':'hover:bg-[#F4FBFF] border-transparent'}`}>
                            <input
                              type="checkbox"
                              checked={selectedDoctors.includes(doc.email)}
                              onChange={() => toggleDoctor(doc.email)}
                              className="w-4 h-4 accent-[#20AA99]"
                            />
                            <div className="flex-1 min-w-0">
                              <p className="text-sm font-medium text-[#2F748E] truncate">{doc.name}</p>
                              <p className="text-xs text-[#2F748E]/50 truncate">{doc.email}</p>
                            </div>
                          </label>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {/* TO: primary email */}
                <div>
                  <label className="block text-sm font-medium text-[#2F748E] mb-2">
                    To: <span className="text-[#2F748E]/40 font-normal">(or type manually)</span>
                  </label>
                  <input
                    type="email"
                    value={doctorEmail}
                    onChange={e=>setDoctorEmail(e.target.value)}
                    placeholder="doctor@example.com"
                    className={inputCls}
                  />
                </div>

                {/* CC preview */}
                {selectedDoctors.length > 0 && (
                  <div className="p-3 rounded-lg bg-[#F4FBFF] border border-[#20AA99]/20">
                    <p className="text-xs font-medium text-[#2F748E] mb-1">
                      CC: <span className="text-[#20AA99]">{selectedDoctors.length} doctor(s)</span>
                    </p>
                    <div className="flex flex-wrap gap-1">
                      {selectedDoctors.map(email => (
                        <span key={email} className="text-xs bg-[#20AA99]/10 text-[#2F748E] px-2 py-0.5 rounded-full border border-[#20AA99]/20">
                          {doctors.find(d=>d.email===email)?.name || email}
                          <button onClick={() => toggleDoctor(email)} className="ml-1 text-[#20AA99]/60 hover:text-red-400">×</button>
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
              {emailError && (
              <div className={`mb-4 p-3 rounded-lg text-sm break-all border ${
                emailError.includes('introuvable') || emailError.toLowerCase().includes('not found')
                  ? 'bg-amber-50 border-amber-300 text-amber-700'
                  : 'bg-red-50 border-red-200 text-red-600'
              }`}>
                {emailError.includes('introuvable') || emailError.toLowerCase().includes('not found') ? '⚠️' : '❌'} {emailError}
              </div>
            )}
              {emailNlpSuccess && <div className="mb-3 p-3 rounded-lg text-sm border bg-green-50 border-green-200 text-green-700 flex items-center gap-2"><CheckCircle2 className="w-4 h-4"/>Orthographe corrigée !</div>}
              {emailNlpError && <div className="mb-3 p-3 rounded-lg text-sm border bg-red-50 border-red-200 text-red-600">❌ {emailNlpError}</div>}
              {sendSuccess && <div className="mb-3 p-3 rounded-lg text-sm border bg-green-50 border-green-200 text-green-700 flex items-center gap-2"><CheckCircle2 className="w-4 h-4"/>Email envoyé avec succès</div>}
              {sendError && <div className="mb-3 p-3 rounded-lg text-sm border bg-red-50 border-red-200 text-red-600">❌ {sendError}</div>}
              {generatedEmail
                ?<div className="mb-4">
                    <div className="flex flex-wrap gap-x-3 gap-y-1 mb-3 pb-3 border-b border-[#20AA99]/20 text-xs">
                      <span className="text-[#2F748E]/60">To:</span><span className="font-medium text-[#2F748E]">{doctorEmail || '—'}</span>
                      <span className="text-[#2F748E]/60">CC:</span><span className="font-medium text-[#2F748E]">{selectedDoctors.length > 0 ? selectedDoctors.join(', ') : '—'}</span>
                      <span className="text-[#2F748E]/60 ml-auto">Subject:</span><span className="font-medium text-[#2F748E]">{emailSubject || '—'}</span>
                    </div>
                    <div className="flex justify-between items-center mb-1">
                      <label className="text-xs font-medium text-[#2F748E]">Email <span className="text-[#20AA99]">(éditable — modifiez avant envoi)</span></label>
                      <span className="text-xs text-[#2F748E]/40">{generatedEmail.length} chars</span>
                    </div>
                    <textarea value={generatedEmail} onChange={e=>setGeneratedEmail(e.target.value)} rows={12} className={textareaCls}/>
                    <div className="mt-4 p-4 rounded-xl border border-dashed border-[#20AA99]/30 bg-[#F4FBFF]">
                      <div className="flex items-center justify-between gap-3 mb-3">
                        <div className="flex items-center gap-2">
                          <Paperclip className="w-4 h-4 text-[#20AA99]" />
                          <h4 className="text-sm font-semibold text-[#2F748E]">Pièces jointes</h4>
                        </div>
                        <span className="text-xs text-[#2F748E]/60">PDF, PNG, JPG, JPEG - 10 MB max par fichier</span>
                      </div>
                      <input
                        ref={attachmentInputRef}
                        type="file"
                        multiple
                        accept=".pdf,.png,.jpg,.jpeg"
                        onChange={handleAttachmentChange}
                        className="block w-full text-sm text-[#2F748E] file:mr-4 file:rounded-lg file:border-0 file:bg-gradient-to-r file:from-[#20AA99] file:to-[#2F748E] file:px-4 file:py-2 file:text-sm file:font-medium file:text-white hover:file:cursor-pointer"
                      />
                      {attachmentError && <p className="mt-2 text-xs text-red-600">❌ {attachmentError}</p>}
                      {attachments.length > 0 && (
                        <div className="mt-3 space-y-2">
                          {attachments.map((file, index) => (
                            <div key={`${file.name}-${file.lastModified}-${index}`} className="flex items-center justify-between gap-3 rounded-lg border border-[#20AA99]/20 bg-white px-3 py-2">
                              <div className="min-w-0">
                                <p className="truncate text-sm font-medium text-[#2F748E]">{file.name}</p>
                                <p className="text-xs text-[#2F748E]/50">{formatBytes(file.size)}</p>
                              </div>
                              <button
                                type="button"
                                onClick={() => removeAttachment(index)}
                                className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-3 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                                Supprimer
                              </button>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                :<div className="p-8 rounded-lg bg-[#F4FBFF] border border-[#20AA99]/20 mb-4 text-center min-h-[160px] flex flex-col items-center justify-center"><Mail className="w-12 h-12 mx-auto text-[#20AA99]/40 mb-3"/><p className="text-[#2F748E]/60">Enter a product name and click "Generate Email"</p></div>
              }
              <div className="flex flex-wrap gap-3 mt-3">
                <button onClick={handleGenerateEmail} disabled={emailLoading||!emailProduct.trim()} className={btnPrimary}>
                  {emailLoading?<><Loader2 className="w-4 h-4 animate-spin"/>Generating...</>:<><Mail className="w-4 h-4"/>Generate Email</>}
                </button>
                {generatedEmail&&<button onClick={handleImproveEmail} disabled={emailNlpLoading} className={btnNlp}>{emailNlpLoading?<><Loader2 className="w-4 h-4 animate-spin"/>Correcting...</>:<><Wand2 className="w-4 h-4"/>Autocorrect</>}</button>}
                {generatedEmail&&<button onClick={()=>copyText(generatedEmail,setEmailCopied)} className={btnSecondary}><Copy className="w-4 h-4"/>{emailCopied?'Copied!':'Copy'}</button>}
              </div>
              {/* ── Bouton Envoyer séparé ── */}
              {generatedEmail&&(
                <div className="mt-3 pt-3 border-t border-[#20AA99]/20">
                  {!doctorEmail.trim()&&<p className="text-xs text-amber-600 mb-2">⚠️ Saisissez l'adresse email principale dans To pour pouvoir envoyer.</p>}
                  <button
                    onClick={handleSendEmail}
                    disabled={sendLoading||!doctorEmail.trim()||!generatedEmail.trim()||!emailSubject.trim()}
                    className={`w-full py-3 rounded-lg font-semibold text-white shadow-lg transition-all flex items-center justify-center gap-2 ${sendLoading||!doctorEmail.trim()||!generatedEmail.trim()||!emailSubject.trim()?'bg-gray-400 cursor-not-allowed':'bg-gradient-to-r from-[#2F748E] to-[#1a5570] hover:shadow-xl'}`}
                  >
                    {sendLoading?<><Loader2 className="w-5 h-5 animate-spin"/>Envoi en cours...</>:<><SendHorizonal className="w-5 h-5"/>Send Email</>}
                  </button>
                </div>
              )}
            </div>
          )}

          <div className={card}>
            <div className="flex items-center gap-2 mb-4"><ImageIcon className="w-5 h-5 text-[#20AA99]"/><h3 className="text-lg font-semibold text-[#2F748E]">AI Visual Suggestions</h3></div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {[1,2,3].map(i=>(
                <div key={i} className="aspect-square rounded-lg bg-gradient-to-br from-[#F4FBFF] to-white border border-[#20AA99]/10 flex items-center justify-center cursor-pointer hover:shadow-lg transition-all">
                  <div className="text-center"><ImageIcon className="w-12 h-12 mx-auto text-[#20AA99]/40 mb-2"/><p className="text-xs text-[#2F748E]/60">Suggested Visual {i}</p></div>
                </div>
              ))}
            </div>
            <button className="w-full mt-4 px-6 py-3 rounded-lg bg-[#F4FBFF] border border-[#20AA99]/20 text-[#2F748E] hover:bg-white transition-colors font-medium">
              <ImageIcon className="w-4 h-4 inline mr-2"/>Generate Visuals
            </button>
          </div>

          <div className={card}>
            <h3 className="text-lg font-semibold text-[#2F748E] mb-4">Campaign Preview</h3>
            <div className="bg-gradient-to-br from-[#F4FBFF] to-white rounded-lg p-6 border border-[#20AA99]/10">
              <div className="aspect-video bg-white rounded-lg mb-4 flex items-center justify-center border border-[#20AA99]/10">
                <div className="text-center p-8">
                  <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-gradient-to-br from-[#20AA99] to-[#2F748E] flex items-center justify-center"><ImageIcon className="w-8 h-8 text-white"/></div>
                  <p className="text-[#2F748E]/60">Your campaign visual will appear here</p>
                </div>
              </div>
              <div className="space-y-3">
                <div><p className="text-xs text-[#2F748E]/60 mb-1">Target Audience</p><p className="text-sm font-medium text-[#2F748E]">{selectedTarget}</p></div>
                <div><p className="text-xs text-[#2F748E]/60 mb-1">Language</p><p className="text-sm font-medium text-[#2F748E]">{selectedLanguage}</p></div>
                <div><p className="text-xs text-[#2F748E]/60 mb-1">Compliance Status</p>
                  <span className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#8ABFA3]/20 text-[#8ABFA3] text-xs font-medium"><CheckCircle2 className="w-3 h-3"/>Approved</span>
                </div>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-gradient-to-br from-[#20AA99] to-[#2F748E] rounded-xl p-6 text-white shadow-lg"><p className="text-sm text-white/80 mb-2">Engagement Rate</p><p className="text-3xl font-bold">85%</p><p className="text-xs text-white/70 mt-2">↑ 15% from average</p></div>
            <div className="bg-gradient-to-br from-[#2F748E] to-[#8ABFA3] rounded-xl p-6 text-white shadow-lg"><p className="text-sm text-white/80 mb-2">Reach</p><p className="text-3xl font-bold">12.5K</p><p className="text-xs text-white/70 mt-2">Target audience</p></div>
            <div className="bg-gradient-to-br from-[#8ABFA3] to-[#20AA99] rounded-xl p-6 text-white shadow-lg"><p className="text-sm text-white/80 mb-2">Compliance</p><p className="text-3xl font-bold">100%</p><p className="text-xs text-white/70 mt-2">Fully validated</p></div>
          </div>
        </div>
      </div>
    </div>
  );
}