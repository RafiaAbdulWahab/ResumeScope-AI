import { AnalyzeClient } from '@/components/analyze/AnalyzeClient';

export const metadata = {
  title: 'Analysis Studio — ResumeScope AI',
  description: 'Upload a PDF resume and job description for grounded ATS scoring and AI rewrites.',
};

export default function AnalyzePage() {
  return <AnalyzeClient />;
}
