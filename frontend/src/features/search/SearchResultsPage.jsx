import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Search } from 'lucide-react';
import { searchErrorMessage, searchRecords } from '../../api/search.api.js';
import { SearchResultButton, searchResultPath } from '../../components/search/GlobalSearch.jsx';

const FILTERS = [
  ['all', 'All', 'all'],
  ['projects', 'Projects', 'projects'],
  ['tasks', 'Tasks', 'tasks'],
  ['people', 'People', 'people'],
  ['teams', 'Teams', 'teams'],
];

export default function SearchResultsPage({ user }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const query = searchParams.get('q') || '';
  const type = searchParams.get('type') || 'all';
  const page = Math.max(1, Number(searchParams.get('page')) || 1);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const normalizedQuery = query.trim();

  const load = useCallback(async signal => {
    if (normalizedQuery.length < 2) {
      setData(null);
      setLoading(false);
      setError('');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const result = await searchRecords({ q: normalizedQuery, type, page, limit: 10, signal });
      setData(result);
    } catch (requestError) {
      if (requestError.name !== 'CanceledError' && requestError.code !== 'ERR_CANCELED') setError(searchErrorMessage(requestError));
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [normalizedQuery, type, page]);

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal);
    return () => controller.abort();
  }, [load]);

  const chooseFilter = value => setSearchParams({ q: query, type: value, page: '1' });
  const changePage = value => setSearchParams({ q: query, type, page: String(value) });
  const openResult = result => navigate(searchResultPath(result, user.role));
  const counts = data?.counts || {};
  const totalLabel = type === 'all' ? data?.total ?? 0 : counts[type] ?? data?.total ?? 0;
  const filterButtons = FILTERS.map(([value, label, countKey]) => ({
    value, label, count: value === 'all' ? Object.values(counts).reduce((sum, count) => sum + count, 0) : counts[countKey] || 0,
  }));

  return (
    <main className="search-results-page">
      <section className="panel search-results-heading">
        <div className="search-results-heading-icon"><Search size={19} /></div>
        <div>
          <span className="section-eyebrow">Workspace search</span>
          <h2>{normalizedQuery ? `Search Results for ${normalizedQuery}` : 'Search your workspace'}</h2>
          <p>{normalizedQuery.length < 2 ? 'Enter at least two characters to search.' : `${totalLabel} matching ${totalLabel === 1 ? 'result' : 'results'}`}</p>
        </div>
      </section>

      <nav className="search-category-filters" aria-label="Filter search results">
        {filterButtons.map(filter => <button
          type="button"
          key={filter.value}
          className={`search-category-filter${type === filter.value ? ' active' : ''}`}
          aria-pressed={type === filter.value}
          onClick={() => chooseFilter(filter.value)}
        >{filter.label}<span>{filter.count}</span></button>)}
      </nav>

      {loading ? <div className="panel search-results-state"><span className="spinner" />Searching...</div>
        : error ? <div className="panel search-results-state search-error-state"><p>{error}</p><button type="button" className="btn btn-small" onClick={() => load()}>Try again</button></div>
            : normalizedQuery.length < 2 ? <div className="panel search-results-state"><div className="empty-state">Start typing to search projects, tasks, people and teams.</div></div>
              : !data?.results?.length ? <div className="panel search-results-state"><div className="empty-state">No results found for your search.</div></div>
              : <>
                <section className="panel search-results-list" aria-label="Search results">
                  {data.results.map(result => <SearchResultButton key={`${result.type}-${result.id}`} result={result} role={user.role} onChoose={openResult} listboxOption={false} />)}
                </section>
                <div className="table-pager search-results-pager">
                  <span>Page {data.page} of {Math.max(1, data.total_pages)}</span>
                  <div>
                    <button type="button" className="btn btn-small" disabled={page <= 1} onClick={() => changePage(page - 1)}>Previous</button>
                    <button type="button" className="btn btn-small" disabled={!data.has_more} onClick={() => changePage(page + 1)}>Next</button>
                  </div>
                </div>
              </>}
    </main>
  );
}
