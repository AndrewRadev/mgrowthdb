Page('.search-page-advanced', function($page) {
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

  function buildNewClause() {
    let template_clause = $page.find('#form-clause-template').html();

    // We need to prepend all names and ids with "clause-N" for uniqueness:
    let clause_index = $page.find('.form-row.clause').length;
    template_clause = template_clause.replaceAll('name="', `name="clauses-${clause_index}-`);
    template_clause = template_clause.replaceAll('id="', `id="clauses-${clause_index}-`);

    return template_clause;
  }
});
