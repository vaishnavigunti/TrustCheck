'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Building2, UserCheck, FileText, Globe, Mail, Upload, X, ArrowRight, Loader2, AlertTriangle } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { api } from '@/lib/api';
import { cn } from '@/lib/utils';

type VerifType = 'email' | 'company' | 'recruiter' | 'offer_letter' | 'website';
type EmailSource = 'paste' | 'file';

const emailInputClass = 'w-full px-3 py-2.5 border rounded-lg bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/30';

const types: { id: VerifType; label: string; desc: string; icon: React.ElementType; emoji: string; hint: string }[] = [
  { id: 'email', label: 'Email', emoji: '✉️', desc: 'Check a message you received', icon: Mail, hint: 'Review the sender, reported authentication, linked domains, and signs of a job scam.' },
  { id: 'company', label: 'Company', emoji: '🏢', desc: 'Check a company’s web presence', icon: Building2, hint: 'We review domain registration data, DNS, HTTPS, and website content for the URL you enter.' },
  { id: 'recruiter', label: 'Recruiter', emoji: '👤', desc: 'Inspect a recruiter’s email domain', icon: UserCheck, hint: 'We check the mail and authentication records for the domain in the recruiter’s address.' },
  { id: 'offer_letter', label: 'Offer Letter', emoji: '📄', desc: 'Extract details from a PDF', icon: FileText, hint: 'We extract details such as company name, contact information, role, and salary when available.' },
  { id: 'website', label: 'Website', emoji: '🌐', desc: 'Review website and domain signals', icon: Globe, hint: 'We review domain registration data, DNS, HTTPS, and website content for the URL you enter.' },
];

async function encodeEmailFile(file: File): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  const chunks = [];
  for (let offset = 0; offset < bytes.length; offset += 16_384) {
    chunks.push(String.fromCharCode(...bytes.subarray(offset, offset + 16_384)));
  }
  return btoa(chunks.join(''));
}

export default function VerifyPage() {
  const router = useRouter();
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [verType, setVerType] = useState<VerifType>('email');
  const [formData, setFormData] = useState({ target_url: '', recruiter_email: '', company_name: '' });
  const [file, setFile] = useState<File | null>(null);
  const [emailSource, setEmailSource] = useState<EmailSource>('paste');
  const [emailFile, setEmailFile] = useState<File | null>(null);
  const [emailForm, setEmailForm] = useState({ sender: '', reply_to: '', subject: '', body: '', expected_domain: '' });

  const selected = types.find((t) => t.id === verType)!;
  const checksMessage = verType === 'email';
  const needsUrl = verType === 'company' || verType === 'website';
  const needsEmail = verType === 'recruiter';
  const needsPdf = verType === 'offer_letter';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (needsPdf && !file) {
      setError('Upload an offer letter PDF to start verification.');
      return;
    }
    if (checksMessage && emailSource === 'file' &&
        (!emailFile || !emailFile.name.toLowerCase().endsWith('.eml') || emailFile.size > 1024 * 1024 || emailFile.size === 0)) {
      setError('Choose an original .eml email file up to 1 MB.');
      return;
    }
    setError(null);
    setIsLoading(true);

    try {
      let emailMessage;
      if (checksMessage) {
        const expectedDomain = emailForm.expected_domain.trim() || undefined;
        emailMessage = emailSource === 'file' && emailFile
          ? { original_base64: await encodeEmailFile(emailFile), expected_domain: expectedDomain }
          : { ...emailForm, expected_domain: expectedDomain };
      }
      let fileId = null;
      if (file) {
        const fd = new FormData();
        fd.append('file', file);
        const up = await api.post('/verifications/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } });
        fileId = up.data.file_id;
      }

      const res = await api.post('/verifications/', {
        verification_type: verType,
        target_url: needsUrl || needsPdf ? formData.target_url || undefined : undefined,
        recruiter_email: needsEmail ? formData.recruiter_email || undefined : undefined,
        company_name: formData.company_name || undefined,
        file_id: fileId,
        email_message: emailMessage,
      });

      router.push(`/verify/${res.data.id}`);
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      setError(err.response?.data?.error?.message ||
        (Array.isArray(detail) ? detail[0]?.msg : detail) ||
        'Verification failed. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6 animate-in">
      {/* Header */}
      <div>
        <h2 className="text-2xl font-bold tracking-tight mb-1">New Verification</h2>
        <p className="text-muted-foreground text-sm">Choose what you want to verify, fill in the details, and we&apos;ll run the checks automatically.</p>
      </div>

      {/* Type selector — larger premium cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        {types.map(({ id, label, desc, emoji }) => (
          <button
            key={id}
            type="button"
            aria-pressed={verType === id}
            onClick={() => { setVerType(id); setError(null); }}
            className={cn(
              'flex flex-col items-start gap-3 p-4 rounded-2xl border-2 text-left transition-all duration-150 cursor-pointer',
              'hover:-translate-y-0.5 hover:shadow-md',
              verType === id
                ? 'border-primary bg-primary/5 shadow-sm'
                : 'border-border hover:border-primary/40 bg-card'
            )}
          >
            <span className="text-2xl">{emoji}</span>
            <div>
              <p className="text-sm font-semibold leading-tight">{label}</p>
              <p className="text-[11px] text-muted-foreground leading-snug mt-0.5">{desc}</p>
            </div>
            {verType === id && (
              <span className="text-[10px] font-semibold bg-primary text-primary-foreground px-2 py-0.5 rounded-full">Selected</span>
            )}
          </button>
        ))}
      </div>

      {/* Info hint */}
      <div className="flex items-start gap-2.5 px-4 py-3 rounded-xl bg-blue-50 border border-blue-100 text-sm text-blue-800">
        <span className="text-base flex-shrink-0">ℹ️</span>
        <p className="leading-relaxed">{selected.hint}</p>
      </div>

      {/* Form */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <selected.icon className="w-5 h-5 text-primary" />
            {selected.label} Verification
          </CardTitle>
          <CardDescription>Fill in the details below to start the automated check.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div role="alert" className="flex items-start gap-2 p-3 text-sm text-destructive bg-destructive/10 rounded-lg">
                <AlertTriangle className="w-4 h-4 mt-0.5 flex-shrink-0" />
                {error}
              </div>
            )}

            {checksMessage && (
              <fieldset className="space-y-4">
                <legend className="text-sm font-semibold">Message source</legend>
                <div className="flex flex-wrap gap-4 text-sm">
                  <label className="flex items-center gap-2">
                    <input type="radio" name="email-source" checked={emailSource === 'paste'}
                      onChange={() => { setEmailSource('paste'); setError(null); }} />
                    Paste message
                  </label>
                  <label className="flex items-center gap-2">
                    <input type="radio" name="email-source" checked={emailSource === 'file'}
                      onChange={() => { setEmailSource('file'); setError(null); }} />
                    Upload original email
                  </label>
                </div>
                {emailSource === 'file' ? (
                  <label className="block space-y-1.5 text-sm">
                    <span className="font-medium">Original email (.eml)</span>
                    <input type="file" accept=".eml,message/rfc822" className={emailInputClass}
                      onChange={(e) => setEmailFile(e.target.files?.[0] || null)} />
                    <span className="block text-xs text-muted-foreground">
                      Up to 1 MB. In Gmail, open the message and choose More, then Download message.
                    </span>
                    {emailFile && <span className="block text-xs">{emailFile.name}</span>}
                  </label>
                ) : (
                  <>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <label className="block space-y-1.5 text-sm">
                        <span className="font-medium">From address</span>
                        <input type="email" required maxLength={320} placeholder="recruiter@example.com"
                          className={emailInputClass} value={emailForm.sender}
                          onChange={(e) => setEmailForm({ ...emailForm, sender: e.target.value })} />
                      </label>
                      <label className="block space-y-1.5 text-sm">
                        <span className="font-medium">Reply-to address (optional)</span>
                        <input type="email" maxLength={320} className={emailInputClass} value={emailForm.reply_to}
                          onChange={(e) => setEmailForm({ ...emailForm, reply_to: e.target.value })} />
                      </label>
                    </div>
                    <label className="block space-y-1.5 text-sm">
                      <span className="font-medium">Subject (optional)</span>
                      <input maxLength={998} className={emailInputClass} value={emailForm.subject}
                        onChange={(e) => setEmailForm({ ...emailForm, subject: e.target.value })} />
                    </label>
                    <label className="block space-y-1.5 text-sm">
                      <span className="font-medium">Message body</span>
                      <textarea required rows={6} maxLength={60_000} className={emailInputClass} value={emailForm.body}
                        onChange={(e) => setEmailForm({ ...emailForm, body: e.target.value })} />
                    </label>
                  </>
                )}
                <label className="block space-y-1.5 text-sm">
                  <span className="font-medium">Official company domain (optional)</span>
                  <input maxLength={253} placeholder="example.com" className={emailInputClass}
                    value={emailForm.expected_domain}
                    onChange={(e) => setEmailForm({ ...emailForm, expected_domain: e.target.value })} />
                  <span className="block text-xs text-muted-foreground">Use the domain you found independently.</span>
                </label>
                <p className="text-xs text-muted-foreground">Message wording checks look for English phrases. History saves the findings and discards the submitted email.</p>
              </fieldset>
            )}

            {(needsUrl || verType === 'offer_letter') && (
              <div className="space-y-1.5">
                <label className="text-sm font-medium">
                  Company Website {needsUrl ? <span className="text-destructive">*</span> : <span className="text-muted-foreground font-normal">(optional)</span>}
                </label>
                <input
                  type="url"
                  placeholder="https://company.com"
                  value={formData.target_url}
                  onChange={(e) => setFormData({ ...formData, target_url: e.target.value })}
                  className="w-full px-3 py-2.5 border rounded-lg bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/30 transition-shadow"
                  required={needsUrl}
                />
                <p className="text-[11px] text-muted-foreground">Enter the official company website URL starting with https://</p>
              </div>
            )}

            {needsEmail && (
              <div className="space-y-1.5">
                <label className="text-sm font-medium">Recruiter Email <span className="text-destructive">*</span></label>
                <input
                  type="email"
                  placeholder="recruiter@company.com"
                  value={formData.recruiter_email}
                  onChange={(e) => setFormData({ ...formData, recruiter_email: e.target.value })}
                  className="w-full px-3 py-2.5 border rounded-lg bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/30 transition-shadow"
                  required
                />
                <p className="text-[11px] text-muted-foreground">The email address the recruiter used to contact you</p>
              </div>
            )}

            <div className="space-y-1.5">
              <label className="text-sm font-medium">Company Name <span className="text-muted-foreground font-normal">(optional)</span></label>
              <input
                type="text"
                placeholder="Acme Corporation"
                value={formData.company_name}
                onChange={(e) => setFormData({ ...formData, company_name: e.target.value })}
                className="w-full px-3 py-2.5 border rounded-lg bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/30 transition-shadow"
              />
              <p className="text-[11px] text-muted-foreground">Helps us identify and label this verification in your history</p>
            </div>

            {needsPdf && (
              <div className="space-y-1.5">
                <label className="text-sm font-medium">Offer Letter PDF *</label>
                {!file ? (
                  <label className="flex flex-col items-center justify-center gap-2 p-8 border-2 border-dashed rounded-lg cursor-pointer hover:bg-accent/30 transition-colors">
                    <Upload className="w-6 h-6 text-muted-foreground" />
                    <span className="text-sm text-muted-foreground">Click to upload PDF</span>
                    <span className="text-xs text-muted-foreground">Max 10MB</span>
                    <input type="file" accept=".pdf" className="hidden" onChange={(e) => setFile(e.target.files?.[0] || null)} />
                  </label>
                ) : (
                  <div className="flex items-center gap-3 p-3 border rounded-lg bg-muted/30">
                    <FileText className="w-5 h-5 text-primary flex-shrink-0" />
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium truncate">{file.name}</p>
                      <p className="text-xs text-muted-foreground">{(file.size / 1024 / 1024).toFixed(2)} MB</p>
                    </div>
                    <button type="button" onClick={() => setFile(null)} className="text-muted-foreground hover:text-destructive">
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                )}
              </div>
            )}

            {!needsPdf && (
              <div className="space-y-1.5">
                <label className="text-sm font-medium">Offer Letter PDF <span className="text-muted-foreground font-normal">(optional)</span></label>
                {!file ? (
                  <label className="flex items-center gap-3 p-3 border rounded-lg cursor-pointer hover:bg-accent/30 transition-colors">
                    <Upload className="w-4 h-4 text-muted-foreground" />
                    <span className="text-sm text-muted-foreground">Upload PDF for extra analysis</span>
                    <input type="file" accept=".pdf" className="hidden" onChange={(e) => setFile(e.target.files?.[0] || null)} />
                  </label>
                ) : (
                  <div className="flex items-center gap-3 p-3 border rounded-lg bg-muted/30">
                    <FileText className="w-5 h-5 text-primary flex-shrink-0" />
                    <span className="text-sm flex-1 truncate">{file.name}</span>
                    <button type="button" onClick={() => setFile(null)} className="text-muted-foreground hover:text-destructive">
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                )}
              </div>
            )}

            <Button type="submit" className="w-full gap-2 h-11" disabled={isLoading}>
              {isLoading ? (
                <><Loader2 className="w-4 h-4 animate-spin" /> Starting verification...</>
              ) : (
                <>Start Verification <ArrowRight className="w-4 h-4" /></>
              )}
            </Button>

            <p className="text-xs text-center text-muted-foreground">
              Checks run in the background — results appear automatically on the next page.
            </p>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
