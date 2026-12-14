Page('.search-page', function($page) {
  // Initialize selection of strains
  let $strainSelect = $page.find('.js-strain-select');
  $strainSelect.select2({
    width: '100%',
    theme: 'custom',
    ajax: {
      url: '/taxa/completion/?with-studies=1',
      dataType: 'json',
      delay: 150,
      cache: true,
      transport: select2TransportWithLoader($strainSelect),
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

  // Initialize selection of metabolites
  $page.find('.js-metabolite-select').each(function() {
    let $select = $(this);

    $select.select2({
      multiple: true,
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
        $item.addClass('small');
        return $item;
      }
    });

    $select.trigger('change');
  });

  // Trigger search automatically
  $page.on('keyup', 'input[name=q]', _.debounce(updateSearch, 200));
  $page.on('change', '.js-strain-select,.js-metabolite-select', updateSearch)
  $page.on('change', '.js-per-page', updateSearch)
  $page.on('change', '.js-publication-type', updateSearch)

  // Make sure the "advanced search" checkbox reflects the current state of the
  // form:
  let $checkbox = $page.find('#advanced-search-input');
  let $inputs = $checkbox.parents('.form-row').nextAll('.form-row.clause');
  if ($inputs.length == 0) {
    $checkbox.prop('checked', false);
  } else {
    $checkbox.prop('checked', true);
  }

  // Trigger initial update on page load:
  setTimeout(updateSearch, 1);

  $page.on('click', '.js-load-more', function(e) {
    e.preventDefault();
    loadNextPage($(this));
  });

  /*
   * Advanced search:
   */

  $page.on('click', '.js-add-clause', function(e) {
    e.preventDefault();

    $button = $(e.currentTarget);
    let new_clause = buildNewClause();
    $button.parents('.form-row').before(new_clause);
  });

  $page.on('click', '.js-remove-clause', function(e) {
    e.preventDefault();

    $clause = $(e.currentTarget).parents('.form-row.clause');
    $clause.remove();
  });

  /*
   * Data search:
   **/
  $page.on('change', '.js-bioreplicate-select,.js-compartment-select', function() {
    let $container = $(this).parents('.js-search-result');
    updateBioreplicateVisibility($container);
  });

  // Trigger search automatically
  $page.on('change', '.js-change-trigger', updateSearch)
  $page.on('keyup', '.js-keyup-trigger', _.debounce(updateSearch, 200));

  // Initialize selection of metabolites
  activateSingleMetaboliteSelect($page);

  $page.find('.js-metabolite-filters').each(function() {
    let $filters = $(this);

    $filters.initClientSideSubform({
      buildSubform: function(index) {
        let templateHtml = $filters.find('template.metabolite-filter-form').html();
        let $metaboliteForm = $("<div />").html(templateHtml).children();
        return $metaboliteForm;
      },

      initializeSubform: function($subform) {
        activateSingleMetaboliteSelect($subform);
      },

      afterRemove: function() {
        updateSearch()
      }
    });
  });

  function activateSingleMetaboliteSelect($container) {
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

      $select.trigger('change');
    });
  };

  function updateSearch() {
    let $searchForm  = $page.find('.js-search-form');
    let $resultsList = $page.find('.js-results-list');

    let $searchInput = $searchForm.find('input[name=q]');
    $searchInput.addClass('loading-input');

    $searchForm.ajaxSubmit({
      success: function(response) {
        $resultsList.html(response);
        $searchInput.removeClass('loading-input');

        initTooltips();
        initCompareButtons($resultsList);
        showTotalCount($resultsList);
      }
    });
  }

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

  function loadNextPage($button) {
    let offset = $page.find('.js-search-result').length;
    let $searchForm  = $page.find('.js-search-form');

    $button.addClass('loading');

    $searchForm.ajaxSubmit({
      urlParams: { offset },
      success: function(response) {
        $button.replaceWith(response);
        initTooltips();
      }
    });
  }

  function buildNewClause() {
    let template_clause = $page.find('#form-clause-template').html();

    // We need to prepend all names and ids with "clause-N" for uniqueness:
    let clause_index = $page.find('.form-row.clause').length;
    template_clause = template_clause.replaceAll('name="', `name="clauses-${clause_index}-`);
    template_clause = template_clause.replaceAll('id="', `id="clauses-${clause_index}-`);

    return template_clause;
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
});
