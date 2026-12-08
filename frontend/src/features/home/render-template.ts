import { createElement, Fragment, type ReactNode } from 'react'

export type Scope = Record<string, unknown>

const PROP_NAMES: Record<string, string> = {
  class: 'className',
  for: 'htmlFor',
  autocomplete: 'autoComplete',
  inputmode: 'inputMode',
  'data-on-click': 'onClick',
  'data-on-pointer-down': 'onPointerDown',
  'data-on-submit': 'onSubmit',
}

const WHOLE_BINDING = /^\{\{\s*([\w.]+)\s*\}\}$/
const BINDING = /\{\{\s*([\w.]+)\s*\}\}/g

function lookUp(path: string, scope: Scope): unknown {
  return path
    .split('.')
    .reduce<unknown>((value, key) => (value as Scope | undefined)?.[key], scope)
}

/** A lone `{{ path }}` keeps the value's type. Bindings inside other text become strings. */
function evaluate(text: string, scope: Scope): unknown {
  const whole = text.match(WHOLE_BINDING)
  if (whole) return lookUp(whole[1], scope)
  return text.replace(BINDING, (_, path: string) => String(lookUp(path, scope) ?? ''))
}

function camelCase(name: string) {
  return name.replace(/-([a-z])/g, (_, letter: string) => letter.toUpperCase())
}

function propName(attribute: string) {
  if (attribute in PROP_NAMES) return PROP_NAMES[attribute]
  if (attribute.startsWith('aria-') || attribute.startsWith('data-')) return attribute
  return camelCase(attribute)
}

function styleObject(css: string) {
  const declarations = css
    .split(';')
    .filter((declaration) => declaration.includes(':'))
    .map((declaration) => {
      const colon = declaration.indexOf(':')
      const property = declaration.slice(0, colon).trim()
      const value = declaration.slice(colon + 1).trim()
      return [property.startsWith('--') ? property : camelCase(property), value]
    })
  return Object.fromEntries(declarations)
}

function elementProps(element: Element, scope: Scope) {
  const props: Scope = {}
  for (const { name, value } of element.attributes) {
    if (name.startsWith('hint-')) continue
    const evaluated = evaluate(value, scope)
    props[propName(name)] = name === 'style' ? styleObject(String(evaluated)) : evaluated
  }
  return props
}

/**
 * Turns a canvas template node into React elements. `<sc-if value>` shows its children when the
 * value is truthy, `<sc-for list as>` repeats them for each item, and `<sc-slot value>` renders a
 * React node from the scope.
 */
export function renderTemplate(node: Node, scope: Scope, key: number): ReactNode {
  if (node.nodeType === Node.TEXT_NODE) return evaluate(node.textContent ?? '', scope) as ReactNode
  if (!(node instanceof Element)) return null

  const children = (childScope: Scope) =>
    Array.from(node.childNodes, (child, index) => renderTemplate(child, childScope, index))

  if (node.localName === 'sc-if') {
    const shown = evaluate(node.getAttribute('value') ?? '', scope)
    return shown ? createElement(Fragment, { key }, ...children(scope)) : null
  }
  if (node.localName === 'sc-slot') {
    const slotted = evaluate(node.getAttribute('value') ?? '', scope) as ReactNode
    return createElement(Fragment, { key }, slotted)
  }
  if (node.localName === 'sc-for') {
    const items = (evaluate(node.getAttribute('list') ?? '', scope) ?? []) as unknown[]
    const itemName = node.getAttribute('as') ?? 'item'
    const repeated = items.map((item, index) =>
      createElement(Fragment, { key: index }, ...children({ ...scope, [itemName]: item })),
    )
    return createElement(Fragment, { key }, repeated)
  }

  const nodes = children(scope)
  return createElement(node.localName, { ...elementProps(node, scope), key }, ...nodes)
}
