import { Component, createElement, Fragment } from 'react'

import template from './canvas/page.html?raw'
import { renderTemplate, type Scope } from './render-template'

const parsed = new DOMParser().parseFromString(template, 'text/html')

/** Base class of the canvas logic: renders the canvas template with the values of `renderVals`. */
export abstract class DCLogic<Props = object> extends Component<Props, Scope> {
  abstract renderVals(): Scope

  render() {
    const values = this.renderVals()
    const nodes = Array.from(parsed.body.childNodes, (node, index) =>
      renderTemplate(node, values, index),
    )
    return createElement(Fragment, null, ...nodes)
  }
}
