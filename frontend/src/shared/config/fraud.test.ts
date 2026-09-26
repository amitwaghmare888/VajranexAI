import { describe, expect, it } from 'vitest'

import { STAGES, stageInfo } from './fraud'

describe('stageInfo', () => {
  it('accepts numbers, codes and backend ids', () => {
    expect(stageInfo(6)?.label).toBe('Account takeover')
    expect(stageInfo('S2')?.shortLabel).toBe('Social eng.')
    expect(stageInfo('S8_MONEY_MOVEMENT')?.number).toBe(8)
  })

  it('rejects anything outside S1 to S8', () => {
    expect(stageInfo('S9')).toBeUndefined()
    expect(stageInfo('S10_X')).toBeUndefined()
    expect(stageInfo('nonsense')).toBeUndefined()
  })

  it('lists the eight backend stage ids in order', () => {
    expect(STAGES.map((stage) => stage.id)).toEqual([
      'S1_INITIAL_CONTACT',
      'S2_SOCIAL_ENGINEERING',
      'S3_PHISHING_DELIVERY',
      'S4_CREDENTIAL_HARVEST',
      'S5_IMPERSONATION',
      'S6_ACCOUNT_TAKEOVER',
      'S7_FINANCIAL_EXPLOITATION',
      'S8_MONEY_MOVEMENT',
    ])
  })
})
