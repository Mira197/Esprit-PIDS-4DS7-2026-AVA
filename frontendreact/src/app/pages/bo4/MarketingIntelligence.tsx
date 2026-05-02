import { Sparkles, Image as ImageIcon, Users, CheckCircle2, Globe, FileText, Mail, Copy, Loader2 } from 'lucide-react';
import { useState } from 'react';

const campaignTargets = ['Doctor', 'Pharmacist', 'Specialist', 'Hospital Administrator'];
const languages = ['English', 'French', 'Arabic'];
const tones = ['Professionnel & inspirant', 'Chaleureux & bienveillant', 'Dynamique & motivant'];
const langMap: Record<string, string> = { English: 'english', French: 'français', Arabic: 'العربية' };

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

  const [emailProduct, setEmailProduct]         = useState('');
  const [doctorEmail, setDoctorEmail]           = useState('');
  const [generatedEmail, setGeneratedEmail]     = useState('');
  const [emailLoading, setEmailLoading]         = useState(false);
  const [emailError, setEmailError]             = useState('');
  const [emailCopied, setEmailCopied]           = useState(false);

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

  const handleGenerateEmail = async () => {
    if (!emailProduct.trim()) return;
    setEmailLoading(true); setEmailError(''); setGeneratedEmail('');
    try {
      const data = await safeFetch(`${API_BASE}/email`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          product:     emailProduct.trim(),
          target:      selectedTarget,
          language:    langMap[selectedLanguage] || 'français',
          doctorEmail: doctorEmail.trim(),
        }),
      });
      setGeneratedEmail(data.emailContent);
    } catch (e: any) {
      setEmailError(e.message);
    } finally {
      setEmailLoading(false);
    }
  };

  const copyText = async (text: string, setCopied: (v: boolean) => void) => {
    try { await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 2000); } catch {}
  };

  const inputCls = "w-full px-4 py-3 rounded-lg border border-[#20AA99]/30 bg-[#F4FBFF] text-[#2F748E] placeholder-[#2F748E]/40 focus:outline-none focus:border-[#20AA99] focus:ring-2 focus:ring-[#20AA99]/20 transition-all";
  const btnPrimary = "flex-1 px-6 py-3 rounded-lg bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white font-medium shadow-lg hover:shadow-xl transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2";
  const btnSecondary = "px-6 py-3 rounded-lg border border-[#20AA99]/20 text-[#2F748E] hover:bg-[#F4FBFF] transition-colors flex items-center gap-2";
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
                <button key={l} onClick={() => setSelectedLanguage(l)} className={`w-full p-3 rounded-lg text-left transition-all font-medium ${selectedLanguage===l?'bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white shadow-lg':'bg-[#F4FBFF] text-[#2F748E] hover:bg-white'}`}>{l}</button>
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
              {generatedCaption
                ? <div className="p-4 rounded-lg bg-[#F4FBFF] border border-[#20AA99]/20 mb-4 min-h-[120px]"><p className="text-[#2F748E] leading-relaxed whitespace-pre-wrap text-sm">{generatedCaption}</p></div>
                : <div className="p-8 rounded-lg bg-[#F4FBFF] border border-[#20AA99]/20 mb-4 text-center min-h-[120px] flex flex-col items-center justify-center"><Sparkles className="w-12 h-12 mx-auto text-[#20AA99]/40 mb-3" /><p className="text-[#2F748E]/60">Enter a product name and click "Generate Caption"</p></div>
              }
              <div className="flex gap-3">
                <button onClick={handleGenerateCaption} disabled={captionLoading||!productName.trim()} className={btnPrimary}>
                  {captionLoading?<><Loader2 className="w-4 h-4 animate-spin"/>Generating...</>:<><Sparkles className="w-4 h-4"/>Generate Caption</>}
                </button>
                {generatedCaption&&<button onClick={()=>copyText(generatedCaption,setCaptionCopied)} className={btnSecondary}><Copy className="w-4 h-4"/>{captionCopied?'Copied!':'Copy'}</button>}
              </div>
            </div>
          )}

          {activeTab === 'email' && (
            <div className={card}>
              <div className="flex items-center gap-2 mb-4"><Mail className="w-5 h-5 text-[#20AA99]" /><h3 className="text-lg font-semibold text-[#2F748E]">Email Marketing</h3></div>
              <div className="space-y-4 mb-4">
                <div>
                  <label className="block text-sm font-medium text-[#2F748E] mb-2">Product Name</label>
                  <input type="text" value={emailProduct} onChange={e=>setEmailProduct(e.target.value)} placeholder="Enter product name..." className={inputCls}/>
                </div>
                <div>
                  <label className="block text-sm font-medium text-[#2F748E] mb-2">Doctor's Email <span className="text-[#2F748E]/40 font-normal">(optional)</span></label>
                  <input type="email" value={doctorEmail} onChange={e=>setDoctorEmail(e.target.value)} placeholder="doctor@example.com" className={inputCls}/>
                </div>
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
              {generatedEmail
                ?<div className="p-4 rounded-lg bg-[#F4FBFF] border border-[#20AA99]/20 mb-4 min-h-[160px]">
                    {doctorEmail&&<div className="flex flex-wrap gap-x-3 gap-y-1 mb-3 pb-3 border-b border-[#20AA99]/20 text-xs"><span className="text-[#2F748E]/60">To:</span><span className="font-medium text-[#2F748E]">{doctorEmail}</span><span className="text-[#2F748E]/60 ml-auto">Subject:</span><span className="font-medium text-[#2F748E]">Présentation produit {emailProduct}</span></div>}
                    <p className="text-[#2F748E] leading-relaxed whitespace-pre-wrap text-sm">{generatedEmail}</p>
                  </div>
                :<div className="p-8 rounded-lg bg-[#F4FBFF] border border-[#20AA99]/20 mb-4 text-center min-h-[160px] flex flex-col items-center justify-center"><Mail className="w-12 h-12 mx-auto text-[#20AA99]/40 mb-3"/><p className="text-[#2F748E]/60">Enter a product name and click "Generate Email"</p></div>
              }
              <div className="flex gap-3">
                <button onClick={handleGenerateEmail} disabled={emailLoading||!emailProduct.trim()} className={btnPrimary}>
                  {emailLoading?<><Loader2 className="w-4 h-4 animate-spin"/>Generating...</>:<><Mail className="w-4 h-4"/>Generate Email</>}
                </button>
                {generatedEmail&&<button onClick={()=>copyText(generatedEmail,setEmailCopied)} className={btnSecondary}><Copy className="w-4 h-4"/>{emailCopied?'Copied!':'Copy'}</button>}
              </div>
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