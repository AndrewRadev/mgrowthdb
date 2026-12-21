Page('.search-page-studies', function($page) {
  // Trigger search automatically
  $page.on('change', '.js-change-trigger', updateSearch)
  $page.on('keyup', '.js-keyup-trigger', _.debounce(updateSearch, 200));

  $page.on('click', '.js-load-more', function(e) {
    e.preventDefault();
    loadNextPage($(this));
  });

  // Trigger initial update on page load:
  setTimeout(updateSearch, 1);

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

  function updateSearch() {
    let $searchForm  = $page.find('.js-search-form');
    let $resultsList = $page.find('.js-results-list');

    let $searchInput = $searchForm.find('input[name=q]');
    $searchInput.addClass('loading-input');

    $searchForm.ajaxSubmit({
      success: function(response) {
        $resultsList.html(response);
        $searchInput.removeClass('loading-input');

        initTooltips($resultsList);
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
        let $response = $(response)
        $button.replaceWith($response);
        initTooltips($response);
      }
    });
  }
});
