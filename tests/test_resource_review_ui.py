"""Exercise the web resource-automation review state with a minimal DOM."""
import shutil
import subprocess
from pathlib import Path

import pytest


def test_review_required_and_unknown_states_do_not_offer_enable():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is not installed")
    app_path = Path(__file__).resolve().parents[1] / "haven" / "web" / "static" / "app.js"
    script = r"""
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync(process.argv[1], 'utf8');
const start = source.indexOf('function renderResourceAutomations() {');
const end = source.indexOf('\nasync function applyResourceAutomationResponse', start);
if (start < 0 || end < 0) throw new Error('resource automation renderer not found');
class Element {
  constructor() { this.childNodes = []; this.textContent = ''; this.hidden = false; }
  appendChild(node) { this.childNodes.push(node); }
}
function render(review) {
  const els = {resourceAutomationsList: new Element(), resourceAutomationsCount: new Element(),
               resourceAutomationsError: new Element()};
  const operational = {rule_id: 'rule'};
  if (review !== 'missing') operational.review_required = review;
  const app = {resourceAutomations: {automations: [{rule_id:'rule', status:'approved', enabled:true,
    spec:{source_text:'Synthetic rule', action:{domain:'computer',action:'noop'},trigger:{kind:'deadline'}}}],
    scheduler:[operational]}};
  const context = {els, app, document:{createElement: () => new Element()},
    authoringButton:(label) => { const element = new Element(); element.textContent = label; return element; }};
  vm.runInNewContext(source.slice(start, end) + '\nrenderResourceAutomations();', context);
  const row = els.resourceAutomationsList.childNodes[0];
  const labels = row.childNodes.flatMap(child => [child.textContent, ...child.childNodes.map(x => x.textContent)]);
  return labels;
}
const required = render(true), unknown = render('missing'), ready = render(false);
if (!required.includes('REVIEW REQUIRED') || required.includes('Pause') || !required.includes('Revoke'))
  throw new Error('review-required rule is presented as runnable');
if (!unknown.includes('REVIEW STATUS UNAVAILABLE') || unknown.includes('Pause') || !unknown.includes('Revoke'))
  throw new Error('missing review state is presented as known');
if (!ready.includes('APPROVED') || !ready.includes('Pause') || !ready.includes('Revoke'))
  throw new Error('ordinary approved rule lost its controls');
"""
    result = subprocess.run([node, "-e", script, str(app_path)], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
