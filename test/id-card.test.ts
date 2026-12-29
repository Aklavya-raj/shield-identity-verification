import { describe, it, expect } from 'vitest'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import IDCard, { formatGspId } from '../components/gsp/id-card'
import MentorReport from '../components/gsp/mentor-report'
import { runPipelineSteps } from '../lib/pipeline'

describe('ID Card component basic', () => {
  it('exports a renderable component', () => {
    expect(typeof IDCard).toBe('function')
  })

  it('formatGspId returns placeholder when missing', () => {
    expect(formatGspId(null)).toBe('AAAA-BBBB-CCCC')
  })

  it('accepts data and pipelineOutputs props without throwing', () => {
    const data = { name: 'Test User', role: 'TEST', region: 'TEST-REGION', capturedImage: 'data:image/png;base64,abc' }
    const pipelineOutputs = { output: { value: 'DLV-REG-ABCD-1234' } }
    expect(() => IDCard({ data, pipelineOutputs })).not.toThrow()
  })
})

describe('simulated values are labelled', () => {
  const shown = async (real: boolean) => {
    const pipelineOutputs = await runPipelineSteps({ hash: 'a'.repeat(64) }, real)
    return {
      card: renderToStaticMarkup(createElement(IDCard, { pipelineOutputs })),
      checklist: renderToStaticMarkup(createElement(MentorReport, { pipelineOutputs, auditLog: [], gspData: null })),
    }
  }

  it('on the card and in the checklist', async () => {
    const { card, checklist } = await shown(false)
    expect(card).toContain('SIMULATED')
    expect(checklist.match(/>Simulated</g)).toHaveLength(5)
    expect(checklist).not.toContain('>OK<')
  })

  it('and real values are not', async () => {
    const { card, checklist } = await shown(true)
    expect(card).not.toContain('SIMULATED')
    expect(checklist).not.toContain('Simulated')
    expect(checklist.match(/>OK</g)).toHaveLength(5)
  })
})
