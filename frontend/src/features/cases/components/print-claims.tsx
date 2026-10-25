import type { CaseClaim } from '../types'
import { PrintSection } from './print-report-sections'

/**
 * Every claim with its status, severity, confidence and independent sources, then its evidence
 * chain: tool, artifact, excerpt, evidence file and full SHA-256. Excerpts are text, never HTML.
 */
export function PrintClaims({ claims }: { claims: CaseClaim[] }) {
  return (
    <PrintSection title="Claims and evidence chains">
      {claims.length === 0 && <p>No claims: no source raised a signal.</p>}
      {claims.map((claim, index) => (
        <article key={claim.id} className="print-claim mt-3 first:mt-0">
          <h3 className="print-heading font-semibold">
            {index + 1}. {claim.statement}
          </h3>
          <p className="mt-0.5 text-[9pt] text-slate-700">
            {claim.status} · {claim.severity} · confidence {claim.confidence.toFixed(2)} ·{' '}
            {claim.families} independent {claim.families === 1 ? 'source' : 'sources'}
            {claim.mitre_ids.length > 0 && ` · MITRE ATT&CK ${claim.mitre_ids.join(', ')}`}
          </p>
          <table className="print-table mt-1.5">
            <thead>
              <tr>
                <th scope="col">Tool</th>
                <th scope="col">Artifact</th>
                <th scope="col">Excerpt</th>
                <th scope="col">Evidence file and SHA-256</th>
              </tr>
            </thead>
            <tbody>
              {claim.chain.map((link) => (
                <tr key={link.artifact_id}>
                  <td>
                    {link.source}
                    <span className="block font-mono text-[8pt] text-slate-600">
                      {link.tool} · {link.family}
                    </span>
                  </td>
                  <td className="font-mono text-[8pt] break-all">{link.artifact_id}</td>
                  <td className="break-words">
                    {link.excerpt ? (
                      <>
                        {link.excerpt.text.slice(0, link.excerpt.highlight_start)}
                        <mark className="bg-slate-200 text-inherit">
                          {link.excerpt.text.slice(
                            link.excerpt.highlight_start,
                            link.excerpt.highlight_end,
                          )}
                        </mark>
                        {link.excerpt.text.slice(link.excerpt.highlight_end)}
                      </>
                    ) : (
                      link.verdict
                    )}
                  </td>
                  <td>
                    {link.evidence_name ?? 'Case-level result (no single file)'}
                    {link.evidence_sha256 && (
                      <span className="block font-mono text-[8pt] break-all">
                        {link.evidence_sha256}
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </article>
      ))}
    </PrintSection>
  )
}
