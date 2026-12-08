import type { PlanProblem } from '@/api/plans'

/** A squad rule and what its check found, in words. No problems means it passes. */
export type RuleResult = { rule: string; problems: string[] }

const OTHER_RULES = 'Other rules'

/** The squad rules in the order they are listed, each with the API's problem codes for it. */
const RULES = [
  { rule: 'Squad of 15', codes: ['wrong_squad_size', 'wrong_position_count'] },
  { rule: 'Budget', codes: ['over_budget'] },
  { rule: 'Three per club', codes: ['too_many_from_club'] },
  { rule: 'Starting eleven', codes: ['invalid_formation'] },
  {
    rule: 'Captain and vice-captain',
    codes: [
      'captain_missing',
      'captain_not_a_starter',
      'vice_captain_missing',
      'vice_captain_not_a_starter',
      'captain_is_vice_captain',
    ],
  },
]

const KNOWN_CODES = new Set(RULES.flatMap((rule) => rule.codes))

function messages(problems: PlanProblem[]): string[] {
  return problems.map((problem) => problem.message)
}

/**
 * Every rule with the API's problems for it. Problems with a code that belongs to no rule are
 * listed under a last row.
 */
export function ruleResults(problems: PlanProblem[]): RuleResult[] {
  const results = RULES.map(({ rule, codes }) => ({
    rule,
    problems: messages(problems.filter((problem) => codes.includes(problem.code))),
  }))
  const others = messages(problems.filter((problem) => !KNOWN_CODES.has(problem.code)))
  return others.length > 0 ? [...results, { rule: OTHER_RULES, problems: others }] : results
}
