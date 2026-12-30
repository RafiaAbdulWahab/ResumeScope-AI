export interface Subscores {
  keyword_match: number;
  impact: number;
  format: number;
  clarity: number;
}

export interface KeywordGap {
  keyword: string;
  importance: 'high' | 'medium' | 'low';
  category: string;
  in_resume: boolean;
}

export interface Suggestion {
  id: string;
  section: string;
  original: string;
  rewritten: string;
  rationale: string;
  grounded_in: string[];
  added_terms: string[];
}

export interface AnalysisResult {
  analysis_id: string;
  ats_score: number;
  subscores: Subscores;
  keyword_gaps: KeywordGap[];
  matched_keywords: string[];
  suggestions: Suggestion[];
  improved_resume: string;
  engine: 'gemini' | 'openai' | 'offline-fallback' | string;
  resume_name: string;
}

export interface StreamStatus {
  stage: string;
  message: string;
}

export interface StreamSuggestionToken {
  index: number;
  id: string;
  token: string;
  section: string;
  original: string;
  rewritten: string;
  first: boolean;
}

export const MAX_FILE_BYTES = 5 * 1024 * 1024;

