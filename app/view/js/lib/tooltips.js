// Initialize tippy popups:
function initTooltips($container) {
  let targets;

  if ($container) {
    targets = $container.find('[data-tooltip]').toArray();
  } else {
    targets = '[data-tooltip]';
  }

  console.log(targets)

  tippy(targets, {
    content: function(element) {
      return element.getAttribute('data-tooltip');
    }
  })
}
