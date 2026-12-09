import type {Arm,Report,Unit} from './types'
import {outcomeOf,words} from './model'

export function SectionFindings({report,arm,onUnit}:{report:Report;arm:Arm;onUnit:(id:string)=>void}) {
  const candidate=report.candidate_audit
  const review=report.section_review??candidate?.section_review
  const units=new Map(report.units.map(unit=>[unit.id,unit]))
  const unresolved=review?.sections.filter(section=>section.unresolved.length)??[]
  const flagged=review?.sections.filter(section=>section.issues.length||section.rows.length)??[]
  const show=(ids:string[])=><ul className="section-evidence">
    {ids.map(id=>units.get(id)).filter((unit):unit is Unit=>!!unit).map(unit=><li key={unit.id}>
      <button className="text-button" onClick={()=>onUnit(unit.id)}>
        {unit.text} <small>{outcomeOf(unit,arm)==='missing'?'Text unmatched':words(outcomeOf(unit,arm))}</small>
      </button>
    </li>)}
  </ul>
  return <div className="section-findings">
    {candidate&&<section>
      <h3>What changed in the new PDF</h3>
      {!candidate.compared&&<p>{candidate.match.summary} Changes could not be established against the uploaded PDF.</p>}
      {candidate.compared&&<><p>Each item was checked again in the final generated PDF.</p>
        {candidate.link_annotations&&<p>{candidate.link_annotations.original===candidate.link_annotations.regenerated?
          `Both PDFs have the same link annotation count (${candidate.link_annotations.original}).`:
          `Link annotation count changed from ${candidate.link_annotations.original} to ${candidate.link_annotations.regenerated} in the new PDF.`}
          {' '}Review individual links to confirm their destinations.</p>}
        {candidate.changes.filter(section=>section.restored.length||section.remaining.length||
          section.regressed.length||section.excluded_visible.length||section.newly_verified.length).map(section=><details key={section.id}>
          <summary>{section.title}</summary>
          {!!section.restored.length&&<><h4>Restored evidence</h4>{show(section.restored)}</>}
          {!!section.remaining.length&&<><h4>Still unmatched or impaired</h4>{show(section.remaining)}</>}
          {!!section.unresolved.length&&<><h4>Still unresolved</h4>{show(section.unresolved)}</>}
          {!!section.regressed.length&&<><h4>Previously verified, now needs review</h4>{show(section.regressed)}</>}
          {!!section.newly_verified.length&&<><h4>Newly verified source items</h4>{show(section.newly_verified)}</>}
          {!!section.excluded_visible.length&&<><h4>Newly visible despite exclusion</h4>{show(section.excluded_visible)}</>}
        </details>)}
        {candidate.possible_additions&&<details>
          <summary>Possible additional text ({candidate.possible_additions.total})</summary>
          <p>{candidate.possible_additions.limitations}</p>
          {candidate.possible_additions.examples.map((item,index)=><p key={index}><strong>Page {item.page}</strong> · {item.text}</p>)}
        </details>}
      </>}
    </section>}
    {review&&<section>
      <h3>{candidate?'Findings in the new PDF':'Sections with possible losses'}</h3>
      {!!flagged.length?<p>These sections have text or functions that could not be matched. Review the evidence before relying on the PDF.</p>:
        <p>No required document sections were flagged for unmatched or impaired content.</p>}
      {flagged.map(section=><details key={section.id}>
        <summary>{section.title}</summary>
        {!!section.issues.length&&<p>{section.issues.length} {section.issues.length===1?'item needs':'items need'} review.</p>}
        {show(section.issues)}
        {section.rows.map(row=><div key={row.id}><h4>Possible missing table row</h4>
          <p>Text from multiple cells did not match. Check the row in the PDF.</p>{show(row.units)}</div>)}
      </details>)}
      <details><summary>Unresolved or unsupported ({review.counts.unresolved})</summary>
        <p>Text matches alone may not establish visibility, link function or which repeated item was printed. Interface and intentional-omission evidence is listed separately below.</p>
        {unresolved.map(section=><details key={section.id}><summary>{section.title} ({section.unresolved.length})</summary>
          {show(section.unresolved)}</details>)}
        <button className="text-button" onClick={()=>onUnit('')}>Browse every source item</button>
      </details>
      {!!review.interface.length&&<details><summary>Browser interface evidence ({review.interface.length})</summary>
        <p>Navigation, search and controls usually matter on the webpage. Require any that belong in your PDF using the item’s export policy.</p>
        {show(review.interface)}</details>}
      {!!review.omissions.length&&<details><summary>Items marked for omission ({review.omissions.length})</summary>{show(review.omissions)}</details>}
      {!!review.exclusion_conflicts?.length&&<details><summary>Visible despite an explicit exclusion ({review.exclusion_conflicts.length})</summary>
        {show(review.exclusion_conflicts)}</details>}
      <details><summary>{candidate?'Re-audit unit counts':'Original audit counts'}</summary><dl>
        <div><dt>Source items</dt><dd>{review.counts.source_items}</dd></div>
        <div><dt>Required unmatched or impaired</dt><dd>{review.counts.required_issues}</dd></div>
        <div><dt>Unresolved</dt><dd>{review.counts.unresolved}</dd></div>
      </dl></details>
    </section>}
  </div>
}
