import type {Arm, Finding, Policy, Report, ScopeGroup, Status, Unit} from './types.ts'

export const STATUSES: Status[] = ['verified','missing','uncertain','unsupported']
export const POLICIES: Policy[] = ['required','optional','excluded','uncertain']
export const STATUS_LABEL = {verified:'Verified',missing:'Missing / impaired',uncertain:'Uncertain',unsupported:'Unsupported'}

export function byteSize(n: number): string {
  if (n < 1024) return n + ' B'
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB'
  return (n / (1024 * 1024)).toFixed(2) + ' MB'
}

export function findingRect(finding: Finding | undefined, page: number, size: [number, number] | undefined) {
  if (!finding?.rectangle || finding.page !== page || !size || finding.display === 'unsupported') return null
  const [l,t,r,b] = finding.rectangle
  const [w,h] = size
  if (![l,t,r,b,w,h].every(Number.isFinite) || w <= 0 || h <= 0 || r <= l || b <= t ||
      l < 0 || t < 0 || r > w || b > h) return null
  return {left:l/w*100+'%',top:t/h*100+'%',width:(r-l)/w*100+'%',height:(b-t)/h*100+'%'}
}

export function filterUnits(units: Unit[], search: string, status: Status | 'all', policy: Policy | 'all') {
  const query=search.trim().toLowerCase()
  return units.filter(unit => (status==='all' || unit.findings.adaptive?.display===status)
    && (policy==='all' || unit.policy.policy===policy)
    && (!query || [unit.text,unit.path,...unit.headings].some(value=>value.toLowerCase().includes(query))))
}

export function countRate(n: number, d: number): string {
  return d ? (100*n/d).toFixed(1)+'%' : 'N/A'
}

export function precisionCounts(row: Record<string,number>): [number, number] {
  const numerator=row.tp??0
  return [numerator,numerator+(row.fp??0)]
}

export function words(s: string): string {
  const text=s.replace(/[_-]/g,' ')
  return text.charAt(0).toUpperCase()+text.slice(1)
}

export const ARM_NAMES: Record<Arm,string>={default:'Default print',adaptive:'Adaptive recovery',blanket:'Blanket recovery'}
export const SCOPE_NAMES:Record<ScopeGroup,string>={visible:'Visible source',collapsed:'Closed sections',hidden:'Hidden interface',navigation:'Navigation or decoration',uncertain:'Unknown source state'}
export function armName(report:Report,arm:Arm) {
  if(report.audit&&arm==='default')return 'Uploaded PDF'
  if(report.candidate_audit&&arm==='adaptive')return 'Regenerated'
  return ARM_NAMES[arm]
}
export const OUTCOMES={recovered:'Recovered',missing:'Missing',impaired:'Impaired',unwanted:'Unwanted restoration',uncertain:'Uncertain',unsupported:'Unsupported',present:'Present'} as const
export type Outcome=keyof typeof OUTCOMES

export function outcomeOf(unit:Unit, arm:Arm):Outcome {
  const before=unit.findings.default
  const after=unit.findings[arm]
  if(after?.audit_status) return after.audit_status
  if(!after||after.display==='uncertain') return 'uncertain'
  if(after.display==='unsupported') return 'unsupported'
  if(after.display==='missing') return after.structural.status==='present'?'impaired':'missing'
  if(arm!=='default'&&before?.display!=='verified'&&(before?.structural.status==='absent'||before?.display==='missing')) {
    return unit.policy.policy==='excluded'?'unwanted':'recovered'
  }
  return 'present'
}

export function priorityFinding(unit:Unit,arm:Arm) {
  if(unit.scope?.group!=='visible'||(unit.audit_policy??unit.policy.policy)==='excluded')return false
  if(unit.scope.interface&&unit.scope.interface!=='interactive'&&unit.policy.origin!=='user')return false
  return ['uncertain','unsupported','missing','impaired'].includes(outcomeOf(unit,arm))
}

export function summarize(report:Report,arm:Arm) {
  const totals={recovered:0,requiredMissing:0,unwanted:0,unresolved:0}
  for(const unit of report.units) {
    const outcome=outcomeOf(unit,arm)
    if(outcome==='recovered') totals.recovered++
    if((outcome==='missing'||outcome==='impaired')&&unit.policy.policy==='required') totals.requiredMissing++
    if(outcome==='unwanted') totals.unwanted++
    if(outcome==='uncertain'||outcome==='unsupported') totals.unresolved++
  }
  return totals
}

export function evidencePage(report:Report,unit:Unit,arm:Arm):number|null {
  const finding=unit.findings[arm]
  const page=finding?.page
  return page&&findingRect(finding,page,report.outputs[arm]?.page_sizes[page-1])?page:null
}

export const artifact=(id:string,file:string)=>'/api/jobs/'+id+'/artifact/'+file
