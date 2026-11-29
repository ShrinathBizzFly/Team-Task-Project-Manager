import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, ArrowRight, CheckCircle2, ClipboardList, FolderKanban, LayoutDashboard, Menu, ShieldCheck, Users, X } from 'lucide-react';

const features = [
  [FolderKanban, 'Project management', 'Create projects, set deadlines, organize project information, and keep progress visible.'],
  [ClipboardList, 'Task management', 'Create tasks, assign owners, set priorities, and follow work through completion.'],
  [Users, 'Team collaboration', 'Organize team members, manage project memberships, and distribute work clearly.'],
  [Activity, 'Progress tracking', 'Monitor project completion, task status, upcoming deadlines, and overdue work.'],
  [ShieldCheck, 'Role-based access', 'Give Admins, Managers, and Employees the workspace and permissions they need.'],
  [LayoutDashboard, 'Dashboard analytics', 'Get a clear view of projects, completed work, task status, and team activity.'],
];

const roles = [
  [ShieldCheck, 'Admin', 'Manage people, projects, and tasks across the workspace while monitoring overall activity.'],
  [FolderKanban, 'Manager', 'Create projects and teams, assign tasks, and keep delivery moving forward.'],
  [ClipboardList, 'Employee', 'See assigned work, update task status, track deadlines, and follow project progress.'],
];

function Brand({ light = false }) {
  return <Link to="/" className={`public-brand ${light ? 'public-brand-light' : ''}`} aria-label="TeamSpace home">
    <span className="public-brand-icon"><CheckCircle2 size={18}/></span><span>TeamSpace</span>
  </Link>;
}

export function LandingPage({ user }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const dashboard = user ? `/${user.role}/dashboard` : '/login';
  const closeMenu = () => setMenuOpen(false);
  return <div className="public-site">
    <header className="public-header">
      <div className="public-nav-wrap">
        <Brand/>
        <button className="public-menu-toggle" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'} onClick={() => setMenuOpen(v => !v)}>
          {menuOpen ? <X size={20}/> : <Menu size={20}/>}
        </button>
        <nav className={`public-nav ${menuOpen ? 'public-nav-open' : ''}`} aria-label="Main navigation">
          <a href="#home" onClick={closeMenu}>Home</a>
          <a href="#features" onClick={closeMenu}>Features</a>
          <a href="#how-it-works" onClick={closeMenu}>How It Works</a>
          <a href="#about" onClick={closeMenu}>About</a>
          <div className="public-nav-actions">
            {user ? <Link className="btn public-login-btn" to={dashboard} onClick={closeMenu}>Open workspace</Link> :
              <Link className="btn btn-primary" to="/login" onClick={closeMenu}>Login</Link>}
          </div>
        </nav>
      </div>
    </header>

    <main>
      <section className="landing-hero" id="home">
        <div className="landing-hero-inner">
          <div className="hero-copy">
            <span className="hero-kicker"><span/> A calmer way to get work done</span>
            <h1>Manage Projects.<br/><em>Empower Teams.</em><br/>Achieve More.</h1>
            <p>One simple workspace to organize projects, assign tasks, collaborate with your team, and track progress — all in one place.</p>
            <div className="hero-actions">
              <Link className="btn btn-primary hero-primary" to="/login">Login to Get Started <ArrowRight size={16}/></Link>
              <Link className="btn hero-secondary" to={user ? dashboard : '/login'}>{user ? 'Open workspace' : 'Login'}</Link>
            </div>
            <div className="hero-highlights">
              <span><CheckCircle2 size={15}/> Smart task management</span>
              <span><CheckCircle2 size={15}/> Real-time project tracking</span>
              <span><CheckCircle2 size={15}/> Organized team collaboration</span>
            </div>
          </div>
          <DashboardPreview/>
        </div>
      </section>

      <section className="landing-section features-section" id="features">
        <div className="section-intro"><span className="section-eyebrow">Built for focused teams</span><h2>Everything You Need to Manage Your Projects</h2><p>Simple tools to keep your projects organized and your team productive.</p></div>
        <div className="feature-grid">{features.map(([Icon,title,description],index)=><article className="feature-card" key={title}>
          <span className={`feature-icon feature-icon-${index%3}`}><Icon size={19}/></span><h3>{title}</h3><p>{description}</p>
        </article>)}</div>
      </section>

      <section className="landing-section how-section" id="how-it-works">
        <div className="section-intro"><span className="section-eyebrow">A simple workflow</span><h2>Manage Your Work in Three Simple Steps</h2></div>
        <div className="steps-grid">
          {[
            ['01','Create Your Project','Start with a project, define its objectives, and set target dates.'],
            ['02','Organize Your Team','Add team members, create tasks, and assign clear responsibilities.'],
            ['03','Track Your Progress','Update task statuses, monitor completion, and achieve your goals.'],
          ].map(([number,title,description])=><article className="step-card" key={number}><span className="step-number">{number}</span><div><h3>{title}</h3><p>{description}</p></div><ArrowRight className="step-arrow" size={18}/></article>)}
        </div>
      </section>

      <section className="landing-section roles-section">
        <div className="section-intro"><span className="section-eyebrow">One shared workspace</span><h2>Designed for Every Team Member</h2></div>
        <div className="role-grid">{roles.map(([Icon,title,description],index)=><article className={`role-card role-card-${index}`} key={title}>
          <span className="role-icon"><Icon size={20}/></span><h3>{title}</h3><p>{description}</p>
        </article>)}</div>
      </section>

      <section className="landing-section about-section" id="about">
        <div className="about-mark"><CheckCircle2 size={24}/></div>
        <div><span className="section-eyebrow">About TeamSpace</span><h2>One Workspace.<br/>Better Teamwork.</h2></div>
        <p>TeamSpace is a simple project and task management platform designed to help teams plan their work, organize responsibilities, and monitor project progress. It brings managers and employees together in one organized workspace.</p>
      </section>

      <section className="landing-cta">
        <div><span className="section-eyebrow">Make room for better work</span><h2>Ready to Organize Your Team's Work?</h2><p>Bring your projects, tasks, and team members together in one place.</p></div>
        <Link className="btn btn-primary hero-primary" to="/login">Login to Get Started <ArrowRight size={16}/></Link>
      </section>
    </main>

    <footer className="public-footer"><div className="footer-main"><div className="footer-brand-block"><Brand light/><p>Plan projects, organize tasks, and help your team move forward together.</p></div>
      <div className="footer-links"><div><strong>Explore</strong><a href="#home">Home</a><a href="#features">Features</a><a href="#about">About</a></div>
        <div><strong>Workspace</strong><Link to="/login">Login</Link></div></div></div>
      <div className="footer-bottom"><span>© {new Date().getFullYear()} TeamSpace. All rights reserved.</span><a href="#home">Back to top ↑</a></div>
    </footer>
  </div>;
}

function DashboardPreview() {
  return <div className="preview-frame" aria-label="Illustration of the TeamSpace project dashboard">
    <div className="preview-topbar"><div className="preview-brand"><span className="preview-logo"><CheckCircle2 size={14}/></span> TeamSpace</div><span className="preview-date">Workspace overview</span><span className="preview-user">TM</span></div>
    <div className="preview-body"><aside className="preview-sidebar"><span className="preview-side-active"><LayoutDashboard size={12}/> Overview</span><span><FolderKanban size={12}/> Projects</span><span><ClipboardList size={12}/> Tasks</span><span><Users size={12}/> Team</span></aside>
      <div className="preview-content"><div className="preview-greeting"><div><small>Good morning, team</small><strong>Project overview</strong></div><span className="preview-chip">This month</span></div>
        <div className="preview-metrics"><div><small>Active projects</small><strong>06</strong><i className="metric-bar yellow-bar"/></div><div><small>Tasks completed</small><strong>24 <small>of 38</small></strong><i className="metric-bar green-bar"/></div></div>
        <div className="preview-project"><div className="preview-row"><span>Project progress</span><small>View all</small></div>
          {[['Food Waste Management','68%','progress-yellow'],['Learning Portal','42%','progress-green']].map(([name,value,style])=><div className="preview-progress-row" key={name}><div><span>{name}</span><b>{value}</b></div><i><em className={style}/></i></div>)}</div>
        <div className="preview-bottom"><div className="preview-tasks"><div className="preview-row"><span>Task status</span><small>Today</small></div><div><i className="mini-dot dot-yellow"/>To do <b>08</b></div><div><i className="mini-dot dot-peach"/>In progress <b>12</b></div><div><i className="mini-dot dot-green"/>Done <b>24</b></div></div>
          <div className="preview-team"><div className="preview-row"><span>Team</span><small>4 members</small></div><div className="preview-avatars"><i>AS</i><i>NK</i><i>RM</i><i>+1</i></div><small className="deadline-label">Next deadline</small><strong>Donation tracking <span>2 days</span></strong></div></div>
      </div>
    </div>
    <span className="preview-float preview-float-top"><CheckCircle2 size={15}/> Milestone completed</span>
    <span className="preview-float preview-float-bottom"><Activity size={15}/> Team progress <b>+18%</b></span>
  </div>;
}
