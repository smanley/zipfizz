import './vendor/model-viewer.min.js';
const model = document.querySelector('model-viewer');
const fallback = document.querySelector('#fallback');
const hint = document.querySelector('#hint');
const reset = document.querySelector('#reset');
const buttons = [...document.querySelectorAll('[data-view]')];
const orbit = model.getAttribute('camera-orbit');
let view = 'empty';
let failed = false;
const views = {
  empty: {asset: 'tower', orbit, alt: model.alt},
  loaded: {asset: 'tower-loaded', orbit, alt: 'White tower with 24 tubes and the blue Zipfizz logo plate installed'},
  plate: {asset: 'logo-plate', orbit: '4deg 82deg 105%', alt: 'Blue plate with the Zipfizz wordmark and circular emblem raised in white'}
};
function showStill() {
  failed = true;
  model.hidden = true;
  reset.hidden = true;
  fallback.src = views[view].asset + '.webp';
  fallback.alt = views[view].alt;
  fallback.hidden = false;
  hint.textContent = 'Still preview · Interactive 3D is unavailable';
}
buttons.forEach(button => button.addEventListener('click', () => {
  if (view === button.dataset.view) return;
  view = button.dataset.view;
  buttons.forEach(b => b.setAttribute('aria-pressed', String(b === button)));
  if (failed) return showStill();
  model.alt = views[view].alt;
  model.cameraOrbit = views[view].orbit;
  model.cameraTarget = 'auto auto auto';
  hint.textContent = 'Loading model…';
  model.src = views[view].asset + '.glb';
}));
model.addEventListener('load', () => {
  hint.textContent = 'Drag to rotate · Scroll or pinch to zoom';
});
model.addEventListener('error', showStill);
reset.addEventListener('click', () => {
  model.cameraOrbit = views[view].orbit;
  model.cameraTarget = 'auto auto auto';
  model.fieldOfView = '28deg';
  model.jumpCameraToGoal();
});
