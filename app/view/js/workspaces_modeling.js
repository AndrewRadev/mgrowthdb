Page('.workspaces-modeling-page', function($page) {
  let chartUrl = $page.data('chartUrl')
  let $form    = $page.find('.js-modeling-form');
  let $submitButton = $form.find('input[type=submit]');

  let orcidId       = $page.data('orcidId');
  let workspaceName = $page.data('workspaceName');

  let $activeRadio = $('.js-trace-row:visible input[type=radio]:checked');

  updateModelFieldVisibility($form);
  if ($activeRadio.length > 0) {
    $submitButton.prop('disabled', false);
    updateChart($activeRadio.first());
    updateSelectedWorkspaceEntry($activeRadio.first());
  } else {
    $submitButton.prop('disabled', true);
  }

  let $pendingIndicators = $page.find('[data-modeling-state=pending]');
  if ($pendingIndicators.length > 0) {
    checkForUpdates();
  }

  $page.find('.js-coefficients-select,.js-fit-select').each(function() {
    let $select = $(this);

    $select.select2({
      multiple: true,
      theme: 'custom',
      width: '100%',
      templateResult: select2WithDescription,
    });

    $select.trigger('change');
  });

  $page.on('change', 'form.js-modeling-form', function(e) {
    let $form = $(e.currentTarget);

    let $activeRadio = $page.find('.js-trace-row:visible input[type=radio]:checked');

    updateModelFieldVisibility($form);
    if ($activeRadio.length > 0) {
      $submitButton.prop('disabled', false);
      updateChart($activeRadio.first());
      updateSelectedWorkspaceEntry($activeRadio.first());
    }
  });

  $page.on('submit', '.js-modeling-form', function(e) {
    e.preventDefault();
    let $form = $(e.currentTarget);

    let $activeRow = $('.js-trace-row.highlight:visible');

    $.ajax({
      url: $form.attr('action'),
      dataType: 'json',
      method: 'POST',
      data: $form.serializeArray(),
      success: function(response) {
        let modelingResultId = response.modelingResultId;

        if ($activeRow.find('[data-modeling-result-id]').length == 0) {
          $activeRow.append(`<div data-modeling-result-id="${modelingResultId}">⏳</div>`);
        }

        checkForUpdates();
      }
    })
  });

  function updateModelFieldVisibility($form) {
    let $modelingType = $form.find('select[name=modelingType]');
    let modelingType = $modelingType.val();

    $form.find('[data-modeling-type]').addClass('hidden');
    $form.find(`[data-modeling-type="${modelingType}"]`).removeClass('hidden');

    $form.find('[data-modeling-input]').addClass('hidden');
    $form.find(`[data-modeling-input-${modelingType}]`).removeClass('hidden');
  }

  function updateChart($radio) {
    let $form = $radio.parents('form');
    $form.find('input').prop('disabled', true);

    let $chart       = $form.find('.js-chart');
    let modelingType = $form.find('select[name=modelingType]').val();
    let logTransform = $form.find('input[name=logTransform]').prop('checked');
    let isPublished  = $form.find('input[name=isPublished]').prop('checked');

    $page.find('.js-trace-row').removeClass('highlight');
    $radio.parents('.js-trace-row').addClass('highlight');

    let workspaceEntryId = $radio.val().replaceAll('workspaceEntry|', '');

    $.ajax({
      url: chartUrl,
      dataType: 'html',
      data: {
        modelingType:     modelingType,
        logTransform:     logTransform,
        isPublished:      isPublished,
        workspaceEntryId: workspaceEntryId,
      },
      success: function(response) {
        let $response = $(response);

        $chart.html($response)
        $chart.find('.js-plotly-plot').each(function() {
          initPlotEvents(this);
        });

        $form.find('input').prop('disabled', false);
        initTooltips($response);
      },
      error: function() {
        $form.find('input').prop('disabled', false);
      }
    });
  }

  function updateSelectedWorkspaceEntry($radio) {
    let radioValue       = $radio.val();
    let measurementLabel = $radio.data('measurementLabel');
    let unitsLabel       = $radio.data('unitsLabel');
    let workspaceEntryId = parseInt(radioValue.replaceAll('workspaceEntry|', ''), 10);

    $page.find('input[name=selectedWorkspaceEntryId]').val(workspaceEntryId);
    $page.find('.js-measurement-label').html(measurementLabel);
    $page.find('.js-units-label').html(unitsLabel);
  }

  function checkForUpdates() {
    $.ajax({
      url: `/workspaces/${orcidId}/${workspaceName}/modeling/check.json`,
      dataType: 'json',
      success: function(response) {
        let $calculationResult = $page.find('.js-calculation-result');
        let allReady = true;

        for (const [resultId, resultState] of Object.entries(response)) {
          let $indicator = $page.find(`[data-modeling-result-id=${resultId}]`);

          if (resultState == 'ready') {
            $indicator.text('✅');
          } else if (resultState == 'error') {
            $indicator.text('❌');
          } else if (resultState == 'pending') {
            allReady = false;
            $indicator.text('⏳');
          }
        }

        if (allReady) {
          $calculationResult.html("Calculations finished. Submit the form to perform another calculation");

          let $activeRadio = $page.find('.js-trace-row:visible input[type=radio]:checked');
          if ($activeRadio.length > 0) {
            updateChart($activeRadio.first());
          }
        } else {
          $calculationResult.html('⏳ Calculating...');
          setTimeout(checkForUpdates, 1000);
        }
      }
    });
  }
})
