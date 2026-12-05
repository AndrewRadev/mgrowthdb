Page('.upload-page .step-content.step-2.active', function($step2) {
  // Initialize selection of existing strains
  let $existingStrainSelect = $step2.find('.js-existing-strain-select');
  $existingStrainSelect.select2({
    existing: true,
    width: '100%',
    theme: 'custom',
    minimumInputLength: 1,
    ajax: {
      url: '/taxa/completion/',
      dataType: 'json',
      delay: 150,
      cache: true,
      transport: select2TransportWithLoader($existingStrainSelect),
    },
    templateResult: select2Highlighter,
  });

  $existingStrainSelect.on('change', function() {
    let $form          = $existingStrainSelect.parents('form');
    let $strainPreview = $form.find('.js-strain-preview');
    let selectedIds    = $existingStrainSelect.val();

    $.ajax({
      url: $form.data('previewUrl'),
      data: {'taxonIds': selectedIds.join(',')},
      method: 'POST',
      success: function(response) {
        $strainPreview.html(response);
      }
    });
  });

  $existingStrainSelect.trigger('change');

  // Initialize creation of custom strains:
  $step2.initAjaxSubform({
    prefixRegex:    /custom_strains-(\d+)-/,
    prefixTemplate: 'custom_strains-{}-',

    buildSubform: function(index) {
      let templateHtml = $('template.custom-strain-form').html();
      let $newForm = $("<div />").html(templateHtml).children();

      $newForm.addPrefix(`custom_strains-${index}-`);

      return $newForm;
    },

    onDuplicate: function($newForm) {
      // Reset name
      $newForm.find('input[name$="name"]').val('');
    },

    initializeSubform: function($subform, index) {
      let $select = $subform.find('.js-single-strain-select');
      let $option = $select.find('option:selected');

      $select.select2({
        placeholder: 'Select closest taxonomic parent',
        theme: 'custom',
        width: '100%',
        minimumInputLength: 1,
        ajax: {
          url: '/taxa/completion/',
          dataType: 'json',
          delay: 100,
          cache: true,
          transport: select2TransportWithLoader($select),
        },
        templateResult: select2Highlighter,
      });

      $select.on('change', function() {
        let $container     = $select.parents('.js-subform-container');
        let $strainPreview = $container.find('.js-parent-preview');
        let selectedId     = $select.val();

        $.ajax({
          url: $container.data('previewUrl'),
          data: {'taxonId': selectedId},
          method: 'POST',
          success: function(response) {
            $strainPreview.html(response);
          }
        });
      });
      $select.trigger('change');
    }
  })
});
