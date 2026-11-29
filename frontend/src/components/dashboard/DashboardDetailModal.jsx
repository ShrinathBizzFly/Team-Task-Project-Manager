import { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';

const CLOSE_ANIMATION_MS = 160;

export function DashboardDetailModal({ title, subtitle, children, onClose }) {
  const [closing, setClosing] = useState(false);
  const closeTimer = useRef(null);
  const closeHandler = useRef(onClose);
  const beginClose = useRef(() => {});

  useEffect(() => {
    closeHandler.current = onClose;
  }, [onClose]);

  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const handleKeyDown = event => {
      if (event.key === 'Escape') beginClose.current();
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener('keydown', handleKeyDown);
      window.clearTimeout(closeTimer.current);
    };
  }, []);

  beginClose.current = () => {
    if (closing) return;
    setClosing(true);
    closeTimer.current = window.setTimeout(() => closeHandler.current(), CLOSE_ANIMATION_MS);
  };

  const closeOnBackdrop = event => {
    if (event.target === event.currentTarget) beginClose.current();
  };

  return (
    <div
      className={`dashboard-detail-backdrop${closing ? ' dashboard-detail-closing' : ''}`}
      onMouseDown={closeOnBackdrop}
    >
      <section
        className="dashboard-detail-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="dashboard-detail-title"
        aria-describedby="dashboard-detail-subtitle"
      >
        <header className="dashboard-detail-modal-head">
          <div>
            <h2 id="dashboard-detail-title">{title}</h2>
            <p id="dashboard-detail-subtitle">{subtitle}</p>
          </div>
          <button
            type="button"
            className="icon-button"
            aria-label={`Close ${title}`}
            onClick={() => beginClose.current()}
            disabled={closing}
          >
            <X size={18} />
          </button>
        </header>
        <div className="dashboard-detail-modal-body">{children}</div>
      </section>
    </div>
  );
}
