export type Policy = 'required' | 'optional' | 'excluded' | 'uncertain'
export type Status = 'verified' | 'missing' | 'uncertain' | 'unsupported'
export type Arm = 'default' | 'adaptive' | 'blanket'
export type ScopeGroup = 'visible'|'collapsed'|'hidden'|'navigation'|'uncertain'
export type CaptureQuality = {
  status:'review'|'captured'; headline:string; signals:{kind:string;message:string}[]
}
export type Run = {
  id: string; title: string; mode: string; created: string; finished?: string;
  guided: boolean; parent?: string; state: 'queued' | 'running' | 'completed' | 'failed';
  events: {name: string; at: string; detail?: string}[]; error?: string; capture_quality?:CaptureQuality
}
export type Finding = {
  display: Status; page: number | null; rectangle: [number, number, number, number] | null;
  audit_status?:'present'|'missing'|'impaired'|'uncertain'|'unsupported';
  structural: {status: string; reason?: string; observed?:string}; visual: {status: string; reason?: string};
  functional: {status: string; reason?: string}
}
export type Unit = {
  id: string; text: string; kind: string; path: string; headings: string[];
  policy: {policy: Policy; confidence: string; origin: 'inferred' | 'user'; evidence: string[]};
  audit_policy?:Policy;
  findings: Partial<Record<Arm, Finding>>;
  scope?:{group:ScopeGroup;screen_visible:boolean|null;print_visible:boolean|null;reason:string;
    interface?:'search'|'navigation'|'accessibility'|'control'|'interactive'|null};
  diagnoses: {cause: string; confidence: string; evidence: string; responsible: string; action?:{op:string;path:string;value:string}|null}[]
}
export type Output = {
  pages: number; bytes: number; seconds: number; page_sizes: [number, number][];
  interventions: number; findings: Partial<Record<Status, number>>
}
export type Candidate = {
  candidate: number; accepted?: boolean; score?: number; error?: string;
  actions: {op: string; path: string; value: string}[];
  applied?: {op:string;path:string;applied:boolean}[]; goals?:string[];
  required_gains?: string[]; rejections?: {reason: string; id?: string}[]; seconds: number
}
export type SectionReview = {
  sections:{id:string;title:string;issues:string[];unresolved:string[];rows:{id:string;units:string[]}[]}[];
  interface:string[];omissions:string[];exclusion_conflicts?:string[];
  counts:{source_items:number;required_issues:number;unresolved:number}
}
export type CandidateAudit = {
  parent:string; original_sha256:string; regenerated_sha256:string; source_manifest_sha256:string;
  match:{status:'matched'|'uncertain'|'mismatch';summary:string;source_title?:string}; verification_run:boolean; compared:boolean;
  link_annotations?:{original:number;regenerated:number};
  section_review:SectionReview|null; seconds:number;
  changes:{id:string;title:string;restored:string[];remaining:string[];unresolved:string[];
    newly_verified:string[];excluded_visible:string[];regressed:string[]}[];
  possible_additions:{total:number;examples:{page:number;text:string}[];limitations:string}|null
}
export type Report = {
  job: string; guided: boolean; browser_version?:string;
  managed_export?:boolean;
  source: {mode: string; url: string; notes: string[]; blocked_resource_count: number; capture_quality?:CaptureQuality;
    capture_scope?:{region:'main'|'body';open:number;closed:number;hidden:number;unsupported:number}|null};
  units: Unit[]; outputs: {default:Output;adaptive?:Output;blanket?:Output}; seconds: number;
  audit?: {pdf_name:string;sha256:string;verification_run:boolean;match:{status:'matched'|'uncertain'|'mismatch';summary:string;
    evidence:string[];matched_units:number;sampled_units:number;source_title?:string;pdf_title?:string}};
  section_review?:SectionReview;
  candidate_audit?:CandidateAudit;
  recovery: {candidate_exports: number; selected_candidate: number | null; fallback: boolean;
    state: string; attempts: Candidate[]; selected_interventions: number; unresolved_required: string[]}
}
export type Demo = {id: string; title: string; label: string; detail: string; case: string}
export type Metric = Record<string, string>
export type Research = {
  kind: string; n_docs: number; metrics: Metric[]; limitations: string[]; recovery_scope: string; formal_status: string;
  accuracy: Record<string, Record<string, number>>;
  thresholds: Record<string, number>
}
