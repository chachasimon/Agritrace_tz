frappe.ready(() => {
  document.querySelectorAll('[data-directory]').forEach((directory) => {
    const controls = directory.querySelector('[data-directory-controls]');
    const search = directory.querySelector('[data-directory-search]');
    const filters = Array.from(directory.querySelectorAll('[data-directory-filter]'));
    const count = directory.querySelector('[data-directory-count]');
    const noResults = directory.querySelector('[data-directory-no-results]');
    const cards = Array.from(directory.querySelectorAll('[data-directory-card]'));

    const updateDirectory = () => {
      const query = search.value.trim().toLocaleLowerCase();
      let visible = 0;
      cards.forEach((card) => {
        const matchesSearch = card.textContent.toLocaleLowerCase().includes(query);
        const matchesFilters = filters.every((filter) =>
          !filter.value || card.getAttribute(`data-filter-${filter.dataset.directoryFilter}`) === filter.value
        );
        card.hidden = !(matchesSearch && matchesFilters);
        if (!card.hidden) visible += 1;
      });
      const label = visible === 1 ? directory.dataset.directorySingular : directory.dataset.directoryPlural;
      count.textContent = `${visible} ${label}`;
      noResults.hidden = visible !== 0;
    };

    search.addEventListener('input', updateDirectory);
    filters.forEach((filter) => filter.addEventListener('change', updateDirectory));
    controls.hidden = false;
  });
});
