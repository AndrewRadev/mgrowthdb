Page('.search-page-experiments', function($page) {
  // Trigger search automatically
  $page.on('change', '.js-change-trigger', updateSearch)
  $page.on('keyup', '.js-keyup-trigger', _.debounce(updateSearch, 200));

  $page.on('click', '.js-load-more', function(e) {
    e.preventDefault();
    loadNextPage($(this));
  });

  // Bioreplicate and compartment dropdowns in each result:
  $page.on('change', '.js-bioreplicate-select,.js-compartment-select', function() {
    let $container = $(this).parents('.js-search-result');
    updateBioreplicateVisibility($container);
  });

  // Strain subform:
  $page.find('.js-strain-filters').each(function() {
    let $filters = $(this);

    $filters.initClientSideSubform({
      buildSubform: function(index) {
        let templateHtml = $filters.find('template.strain-filter-form').html();
        let $strainForm = $("<div />").html(templateHtml).children();
        return $strainForm;
      },

      initializeSubform: function($subform) {
        initStrainSelects($subform);
      },

      afterRemove: function() {
        updateSearch()
      }
    });
  });

  // Metabolite subform:
  $page.find('.js-metabolite-filters').each(function() {
    let $filters = $(this);

    $filters.initClientSideSubform({
      buildSubform: function(index) {
        let templateHtml = $filters.find('template.metabolite-filter-form').html();
        let $metaboliteForm = $("<div />").html(templateHtml).children();
        return $metaboliteForm;
      },

      initializeSubform: function($subform) {
        initMetaboliteSelects($subform);
      },

      afterRemove: function() {
        updateSearch()
      }
    });
  });

  // "Download all" button, create a form and submit it
  $page.on('click', '.js-download-all', function() {
    let $button = $(this);
    let $downloadForm = $('<form>');
    $downloadForm.attr('method', 'POST');
    $downloadForm.attr('action', $button.data('url'));

    // Get the ids from the compare buttons:
    let $compareButtons = $page.find('.js-compare:visible a');
    let [contextIds, _] = getCompareIds($compareButtons);

    for (let contextId of contextIds) {
      $downloadForm.append(`<input name="contextId" value="${contextId}" />`)
    }

    $downloadForm.addClass('hidden');
    $('body').append($downloadForm);
    $downloadForm.submit();
    $downloadForm.remove();
  });

  // "Compare all"/"Uncompare all" buttons:
  $page.on('click', '.js-compare-all', function() {
    let $compareAllButton = $(this);
    let $compareButtons = $page.find('.js-compare:visible a');
    let [contextIds, modelIds] = getCompareIds($compareButtons);

    updateCompareData('add', contextIds, modelIds, function(compareData) {
      $compareButtons.each(function() {
        let $button    = $(this);
        let $wrapper   = $button.parents('.js-compare');
        let $container = $button.parents('.js-compare-container');

        $wrapper.addClass('hidden');
        $container.find('.js-uncompare').removeClass('hidden');

        // Hide "compare" button, show "uncompare" button
        $wrapper.addClass('hidden');
        $container.find('.js-uncompare').removeClass('hidden');
      });

      // Hide this button, show "uncompare all":
      $compareAllButton.addClass('hidden');
      $page.find('.js-uncompare-all').removeClass('hidden');
    });
  });

  $page.on('click', '.js-uncompare-all', function() {
    let $uncompareAllButton = $(this);
    let $uncompareButtons = $page.find('.js-uncompare:visible a');
    let [contextIds, modelIds] = getCompareIds($uncompareButtons);

    updateCompareData('remove', contextIds, modelIds, function(compareData) {
      $uncompareButtons.each(function() {
        let $button    = $(this);
        let $wrapper   = $button.parents('.js-uncompare');
        let $container = $button.parents('.js-compare-container');

        $wrapper.addClass('hidden');
        $container.find('.js-compare').removeClass('hidden');

        // Hide "compare" button, show "uncompare" button
        $wrapper.addClass('hidden');
        $container.find('.js-compare').removeClass('hidden');

        // Hide this button, show "compare all":
        $uncompareAllButton.addClass('hidden');
        $page.find('.js-compare-all').removeClass('hidden');
      });
    });
  });

  // Initialize selection dropdowns

  // Techniques:
  $page.find('.js-technique-select').each(function() {
    let $select = $(this);

    $select.select2({
      multiple: true,
      width: '100%',
      theme: 'custom',
      templateResult: function(state) {
        let $item = select2Highlighter(state);
        let $element = $(state.element);
        let shortName = $element.text();
        let longName = $element.data('longName');

        if (longName != shortName) {
          $item.append(`<span class="help smaller inline">${longName}</span>`);
        }

        return $item;
      }
    });
  });

  initStrainSelects($page);
  initMetaboliteSelects($page);

  // Trigger initial update on page load:
  setTimeout(updateSearch, 1);

  function updateSearch() {
    let $searchForm  = $page.find('.js-search-form');
    let $resultsList = $page.find('.js-results-list');

    let $searchInput = $searchForm.find('input[name=q]');
    $searchInput.addClass('loading-input');

    $searchForm.ajaxSubmit({
      success: function(response) {
        let $response = $(response);

        $resultsList.html($response);
        $searchInput.removeClass('loading-input');

        initTooltips($resultsList);
        initCompareButtons($resultsList);
        showTotalCount($resultsList);
      }
    });
  }

  function loadNextPage($button) {
    let offset = $page.find('.js-search-result').length;
    let $searchForm  = $page.find('.js-search-form');

    $button.addClass('loading');

    $searchForm.ajaxSubmit({
      urlParams: { offset },
      success: function(response) {
        let $response = $(response);
        $button.replaceWith($response);
        initTooltips($response);
      }
    });
  }

  function initStrainSelects($container) {
    $container.find('.js-single-strain-select').each(function() {
      let $select = $(this);

      $select.select2({
        width: '100%',
        theme: 'custom',
        ajax: {
          url: '/taxa/completion/?with-studies=1',
          dataType: 'json',
          delay: 150,
          cache: true,
          transport: select2TransportWithLoader($select),
        },
        templateResult: function(state) {
          let $item = select2Highlighter(state);
          $item.addClass('search-ncbi-result');

          let extra = state.extra || {};

          if (extra.rank) {
            $item.attr('data-rank', extra.rank);
            $item.append(`<span class="rank">${extra.rank}</span>`)
          }

          return $item;
        }
      });
    });
  };

  function initMetaboliteSelects($container) {
    $container.find('.js-single-metabolite-select').each(function() {
      let $select = $(this);

      $select.select2({
        theme: 'custom',
        width: '100%',
        ajax: {
          url: '/metabolites/completion/?with-studies=1',
          dataType: 'json',
          delay: 100,
          cache: true,
        },
        templateResult: function(state) {
          let $item = select2Highlighter(state);
          $item.addClass('smaller');
          return $item;
        }
      });
    });
  };

  function showTotalCount($container) {
    let $resultsCount = $page.find('.js-results-count')
    if ($resultsCount.length == 0) {
      return;
    }

    let searchMetadataText = $.trim($container.find('template.js-search-metadata').first().html());
    if (searchMetadataText == '') {
      $resultsCount.addClass('hidden');
      return;
    }

    let searchMetadata = JSON.parse(searchMetadataText);
    $resultsCount.find('.js-count').html(searchMetadata.totalCount);
    $resultsCount.removeClass('hidden');
  }

  function updateBioreplicateVisibility($searchResult) {
    let $bioreplicateSelect = $searchResult.find('.js-bioreplicate-select');
    let bioreplicateId = $bioreplicateSelect.find('option:selected').data('bioreplicateId');

    let $compartmentSelect = $searchResult.find('.js-compartment-select');
    let compartmentId = $compartmentSelect.find('option:selected').data('compartmentId');

    let $containers = $searchResult.find('.js-bioreplicate-container');
    $containers.addClass('hidden');

    // Show all containers with this bioreplicate id
    let $bioreplicateContainers = $containers.filter(`[data-bioreplicate-id="${bioreplicateId}"]`)
    $bioreplicateContainers.removeClass('hidden');

    // Only if compartments are present, hide the ones that are different from the selected one:
    if (compartmentId) {
      $bioreplicateContainers.addClass('hidden');
      $bioreplicateContainers.filter(`[data-compartment-id="${compartmentId}"]`).removeClass('hidden');
    }
  }

  function getCompareIds($buttons) {
    let contextIds = new Set();
    let modelIds   = new Set();

    $buttons.each(function() {
      let $button = $(this);
      let $container = $button.parents('.js-compare-container');

      for (let contextId of getDataIds($container, 'contextIds')) {
        contextIds.add(contextId);
      }
      for (let modelId of getDataIds($container, 'modelIds')) {
        modelIds.add(modelId);
      }
    });

    return [contextIds, modelIds]
  }
});
