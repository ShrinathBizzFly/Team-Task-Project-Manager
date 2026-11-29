import { useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { BriefcaseBusiness, CheckCircle2, ClipboardList, FolderKanban, Search, Users, X } from 'lucide-react';
import { searchErrorMessage, searchRecords } from '../../api/search.api.js';
import { formatRole } from '../../utils/userDisplay.js';

const CATEGORIES = [
  { key: 'project', label: 'Projects', Icon: FolderKanban },
  { key: 'task', label: 'Tasks', Icon: ClipboardList },
  { key: 'person', label: 'People', Icon: Users },
  { key: 'team', label: 'Teams', Icon: BriefcaseBusiness },
];

function resultDescription(result) {
  if (result.type === 'project') return `${result.description || 'Project'} | ${result.status} | ${result.progress}% complete`;
  if (result.type === 'task') return `${result.project} | ${result.assignee} | ${result.priority} priority | ${result.status} | Due ${result.due_date}`;
  if (result.type === 'person') return `${result.email} | ${formatRole(result.role)} | ${result.is_active ? 'Active' : 'Inactive'}`;
  return [result.description, result.manager ? `Managed by ${result.manager}` : '', `${result.member_count} members`].filter(Boolean).join(' | ');
}

export function searchResultPath(result, role) {
  const base = `/${role}`;
  if (result.type === 'project') return `${base}/projects/${result.id}`;
  if (result.type === 'task') return `${base}/tasks?task_id=${result.id}`;
  if (result.type === 'person') {
    return role === 'admin' ? `${base}/users?search=${encodeURIComponent(result.title)}` : `${base}/team?search=${encodeURIComponent(result.title)}`;
  }
  return `${base}/team`;
}

export function SearchResultButton({ result, role, onChoose, active = false, id, listboxOption = true }) {
  const category = CATEGORIES.find(item => item.key === result.type);
  const Icon = category?.Icon || CheckCircle2;
  return (
    <button
      id={id}
      type="button"
      role={listboxOption ? 'option' : undefined}
      aria-selected={listboxOption ? active : undefined}
      className={`global-search-result${active ? ' active' : ''}${listboxOption ? '' : ' search-page-result'}`}
      onClick={() => onChoose(result)}
      onMouseEnter={() => onChoose(result, true)}
    >
      <span className={`global-search-result-icon ${result.type}`}><Icon size={15} /></span>
      <span className="global-search-result-copy">
        <strong>{result.title}</strong>
        <small>{resultDescription(result)}</small>
      </span>
      <span className="global-search-result-type">{category?.label || 'Result'}</span>
    </button>
  );
}

export default function GlobalSearch({ user }) {
  const [query, setQuery] = useState('');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const container = useRef(null);
  const input = useRef(null);
  const location = useLocation();
  const navigate = useNavigate();

  const normalizedQuery = query.trim();
  const items = useMemo(() => data?.results || [], [data]);

  useEffect(() => {
    if (location.pathname === '/search') {
      setQuery(new URLSearchParams(location.search).get('q') || '');
      setOpen(false);
    }
  }, [location.pathname, location.search]);

  useEffect(() => {
    const focusSearch = event => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        input.current?.focus();
        setOpen(true);
      }
    };
    document.addEventListener('keydown', focusSearch);
    return () => document.removeEventListener('keydown', focusSearch);
  }, []);

  useEffect(() => {
    if (!open) return undefined;
    const closeOutside = event => {
      if (!container.current?.contains(event.target)) setOpen(false);
    };
    const closeEscape = event => {
      if (event.key === 'Escape') {
        setOpen(false);
        setActiveIndex(-1);
      }
    };
    document.addEventListener('pointerdown', closeOutside);
    document.addEventListener('keydown', closeEscape);
    return () => {
      document.removeEventListener('pointerdown', closeOutside);
      document.removeEventListener('keydown', closeEscape);
    };
  }, [open]);

  useEffect(() => {
    const controller = new AbortController();
    if (!open || normalizedQuery.length < 2) {
      setData(null);
      setLoading(false);
      setError('');
      setActiveIndex(-1);
      return () => controller.abort();
    }

    setLoading(true);
    setError('');
    const timer = window.setTimeout(() => {
      searchRecords({ q: normalizedQuery, type: 'all', page: 1, limit: 5, signal: controller.signal })
        .then(result => setData(result))
        .catch(requestError => {
          if (requestError.name !== 'CanceledError' && requestError.code !== 'ERR_CANCELED') setError(searchErrorMessage(requestError));
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });
    }, 350);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [normalizedQuery, open]);

  const navigateToResults = () => {
    if (normalizedQuery.length < 2) return;
    setOpen(false);
    navigate(`/search?q=${encodeURIComponent(normalizedQuery)}`);
  };

  const navigateToResult = result => {
    setOpen(false);
    navigate(searchResultPath(result, user.role));
  };

  const handleKeyDown = event => {
    if (event.key === 'ArrowDown' && items.length) {
      event.preventDefault();
      setActiveIndex(index => (index + 1) % items.length);
    } else if (event.key === 'ArrowUp' && items.length) {
      event.preventDefault();
      setActiveIndex(index => (index <= 0 ? items.length - 1 : index - 1));
    } else if (event.key === 'Enter') {
      event.preventDefault();
      if (activeIndex >= 0 && items[activeIndex]) navigateToResult(items[activeIndex]);
      else navigateToResults();
    }
  };

  return (
    <div className="global-search" ref={container}>
      <div className={`global-search-field${open ? ' focused' : ''}`}>
        <Search size={17} aria-hidden="true" />
        <input
          ref={input}
          type="search"
          value={query}
          placeholder="Search anything..."
          aria-label="Search anything"
          aria-autocomplete="list"
          aria-expanded={open}
          aria-controls="global-search-results"
          aria-activedescendant={activeIndex >= 0 ? `global-search-option-${activeIndex}` : undefined}
          onFocus={() => setOpen(true)}
          onChange={event => { setQuery(event.target.value); setOpen(true); setActiveIndex(-1); }}
          onKeyDown={handleKeyDown}
        />
        {query ? (
          <button type="button" className="global-search-clear" aria-label="Clear search" onClick={() => { setQuery(''); setData(null); setError(false); input.current?.focus(); }}>
            <X size={15} />
          </button>
        ) : <kbd>Ctrl K</kbd>}
      </div>

      {open && <div className="global-search-popover" id="global-search-results" role="listbox" aria-label="Search suggestions">
        {normalizedQuery.length < 2 ? <div className="global-search-message">Start typing to search projects, tasks, people and teams.</div>
          : loading ? <div className="global-search-message"><span className="spinner" />Searching...</div>
          : error ? <div className="global-search-message search-error">{error}</div>
              : !items.length ? <div className="global-search-message">No results found for your search.</div>
                : <>
                  {CATEGORIES.map(category => {
                    const matches = items.filter(item => item.type === category.key);
                    if (!matches.length) return null;
                    return <section className="global-search-group" key={category.key} aria-label={category.label}>
                      <h3>{category.label}</h3>
                      {matches.map(result => {
                        const index = items.findIndex(item => item.type === result.type && item.id === result.id);
                        return <SearchResultButton key={`${result.type}-${result.id}`} id={`global-search-option-${index}`} result={result} role={user.role} active={activeIndex === index} onChoose={(item, hover) => hover ? setActiveIndex(index) : navigateToResult(item)} />;
                      })}
                    </section>;
                  })}
                  <button type="button" className="global-search-view-all" onClick={navigateToResults}>View all results</button>
                </>}
      </div>}
    </div>
  );
}
