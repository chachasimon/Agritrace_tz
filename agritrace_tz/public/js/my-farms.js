frappe.ready(() => {
  const filters = document.querySelector('[data-farm-filters]');
  if (!filters) return;

  const search = document.querySelector('#farm-search');
  const status = document.querySelector('#farm-status');
  const count = document.querySelector('[data-farm-count]');
  const noResults = document.querySelector('[data-farm-no-results]');
  const cards = Array.from(document.querySelectorAll('[data-farm-card]'));

  const updateFarms = () => {
    const query = search.value.trim().toLocaleLowerCase();
    let visible = 0;
    cards.forEach((card) => {
      const matchesSearch = card.textContent.toLocaleLowerCase().includes(query);
      const matchesStatus = !status.value || card.dataset.farmStatus === status.value;
      card.hidden = !(matchesSearch && matchesStatus);
      if (!card.hidden) visible += 1;
    });
    count.textContent = `${visible} farm${visible === 1 ? '' : 's'}`;
    noResults.hidden = visible !== 0;
  };

  search.addEventListener('input', updateFarms);
  status.addEventListener('change', updateFarms);
  filters.hidden = false;
});
