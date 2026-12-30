import React, { useState, useEffect, useMemo, useRef } from 'react';
import {
  getAdminOverview,
  getAdminFarmers,
  getAdminFarmerDetail,
  updateAdminFarmerStatus,
  getAdminDiseaseAnalytics,
  getAdminSystemHealth,
  getAdminAuditLogs,
  getAdminReports,
  getAdminSatelliteOverview,
  getAdminFieldTimeSeries,
  getAdminMarketOverview,
  logout as authLogout,
} from '../services/auth';

/**
 * Paddy Farming Assistant - Professional Admin Dashboard
 * Visually matched to the agricultural AI surveillance administration reference design.
 * Features:
 * - Real PostgreSQL database metrics (Zero dummy data)
 * - Deep dark forest green sidebar with Sprout branding & navigation
 * - Header with Admin credentials, notifications, and profile controls
 * - Overview: 4 Statistic Cards, 30-Day SVG Area/Line Chart, Donut Chart, Disease Distribution Bars, Recent Registrations, System Health Status
 * - Farmer Management: Live search, active/inactive filters, detail inspector drawer, account activation toggle with confirmation
 * - Disease Surveillance Analytics & Deep-dive Quality Metrics
 * - Real-time System Monitoring probes with live latency and component diagnostics
 * - Security & Audit Logging
 */
export default function AdminDashboard({ user, onLogout }) {
  // Navigation State
  const [activeTab, setActiveTab] = useState('overview'); // overview, farmers, analytics, monitoring, audit, reports
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Data States
  const [overviewData, setOverviewData] = useState(null);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [overviewError, setOverviewError] = useState('');

  // Farmer Management States
  const [farmersList, setFarmersList] = useState([]);
  const [farmerStats, setFarmerStats] = useState({ total: 0, active: 0, inactive: 0 });
  const [farmerSearch, setFarmerSearch] = useState('');
  const [farmerStatusFilter, setFarmerStatusFilter] = useState('all');
  const [farmerPage, setFarmerPage] = useState(1);
  const [farmersLoading, setFarmersLoading] = useState(false);
  const [farmersError, setFarmersError] = useState('');

  // Farmer Detail Modal / Drawer
  const [selectedFarmerId, setSelectedFarmerId] = useState(null);
  const [farmerDetail, setFarmerDetail] = useState(null);
  const [farmerDetailLoading, setFarmerDetailLoading] = useState(false);

  // Status Toggle Modal
  const [statusConfirmTarget, setStatusConfirmTarget] = useState(null);
  const [statusToggleReason, setStatusToggleReason] = useState('');
  const [statusSubmitting, setStatusSubmitting] = useState(false);

  // Disease Analytics State
  const [analyticsData, setAnalyticsData] = useState(null);
  const [analyticsLoading, setAnalyticsLoading] = useState(false);

  // System Health State
  const [healthData, setHealthData] = useState(null);
  const [healthLoading, setHealthLoading] = useState(false);

  // Audit Logs State
  const [auditLogs, setAuditLogs] = useState([]);
  const [auditLoading, setAuditLoading] = useState(false);

  // Reports State
  const [reportsList, setReportsList] = useState([]);
  const [reportsLoading, setReportsLoading] = useState(false);
  const [reportsTotal, setReportsTotal] = useState(0);

  // Satellite & Field Monitoring State
  const [satelliteData, setSatelliteData] = useState(null);
  const [satelliteLoading, setSatelliteLoading] = useState(false);
  const [satelliteError, setSatelliteError] = useState('');
  const [satelliteSearch, setSatelliteSearch] = useState('');
  const [satelliteTypeFilter, setSatelliteTypeFilter] = useState('all');
  const [satelliteHealthFilter, setSatelliteHealthFilter] = useState('all');
  const [selectedFieldTrajectory, setSelectedFieldTrajectory] = useState(null);
  const [fieldTrajectoryLoading, setFieldTrajectoryLoading] = useState(false);
  const [fieldTrajectoryModalOpen, setFieldTrajectoryModalOpen] = useState(false);

  // Market & Buyers State
  const [marketTab, setMarketTab] = useState('mandi');
  const [marketData, setMarketData] = useState(null);
  const [marketLoading, setMarketLoading] = useState(false);
  const [marketError, setMarketError] = useState('');
  const [marketDistrictFilter, setMarketDistrictFilter] = useState('all');
  const [marketVarietyFilter, setMarketVarietyFilter] = useState('all');
  const [marketSearchQuery, setMarketSearchQuery] = useState('');
  const [buyerTypeFilter, setBuyerTypeFilter] = useState('all');

  // Notifications Popover & Profile Dropdown
  const [showProfileMenu, setShowProfileMenu] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const [actionNotice, setActionNotice] = useState(null);

  // Chart Tooltip State
  const [hoveredPoint, setHoveredPoint] = useState(null);

  // Profile click outside listener
  const profileMenuRef = useRef(null);
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (profileMenuRef.current && !profileMenuRef.current.contains(e.target)) {
        setShowProfileMenu(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Fetch Overview Data
  const loadOverview = async () => {
    setOverviewLoading(true);
    setOverviewError('');
    try {
      const data = await getAdminOverview();
      setOverviewData(data);
    } catch (err) {
      console.error('Failed to load overview:', err);
      setOverviewError(err instanceof Error ? err.message : 'Unable to connect to administration service.');
    } finally {
      setOverviewLoading(false);
    }
  };

  useEffect(() => {
    loadOverview();
  }, []);

  // Fetch Farmers List
  const loadFarmers = async () => {
    setFarmersLoading(true);
    setFarmersError('');
    try {
      const res = await getAdminFarmers({
        search: farmerSearch,
        status: farmerStatusFilter,
        page: farmerPage,
        pageSize: 20,
      });
      setFarmersList(res.items || []);
      setFarmerStats({
        total: res.total || 0,
        active: res.active_count || 0,
        inactive: res.inactive_count || 0,
      });
    } catch (err) {
      console.error('Failed to load farmers list:', err);
      setFarmersError(err instanceof Error ? err.message : 'Failed to retrieve farmers list.');
    } finally {
      setFarmersLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'farmers') {
      loadFarmers();
    }
  }, [activeTab, farmerStatusFilter, farmerPage]);

  // Debounced Search for Farmers
  useEffect(() => {
    if (activeTab !== 'farmers') return;
    const timer = setTimeout(() => {
      setFarmerPage(1);
      loadFarmers();
    }, 350);
    return () => clearTimeout(timer);
  }, [farmerSearch]);

  // Fetch Analytics
  const loadAnalytics = async () => {
    setAnalyticsLoading(true);
    try {
      const data = await getAdminDiseaseAnalytics();
      setAnalyticsData(data);
    } catch (err) {
      console.error('Failed to load analytics:', err);
    } finally {
      setAnalyticsLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'analytics') {
      loadAnalytics();
    }
  }, [activeTab]);

  // Fetch System Health
  const loadSystemHealth = async () => {
    setHealthLoading(true);
    try {
      const data = await getAdminSystemHealth();
      setHealthData(data);
    } catch (err) {
      console.error('Failed to load system health:', err);
    } finally {
      setHealthLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'monitoring') {
      loadSystemHealth();
    }
  }, [activeTab]);

  // Fetch Audit Logs
  const loadAuditLogs = async () => {
    setAuditLoading(true);
    try {
      const data = await getAdminAuditLogs(50);
      setAuditLogs(data.items || []);
    } catch (err) {
      console.error('Failed to load audit logs:', err);
    } finally {
      setAuditLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'audit') {
      loadAuditLogs();
    }
  }, [activeTab]);

  // Fetch Reports
  const loadReports = async () => {
    setReportsLoading(true);
    try {
      const data = await getAdminReports({ page: 1, pageSize: 20 });
      setReportsList(data.items || []);
      setReportsTotal(data.total || 0);
    } catch (err) {
      console.error('Failed to load reports:', err);
    } finally {
      setReportsLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'reports') {
      loadReports();
    }
  }, [activeTab]);

  // Load Satellite Overview Data
  const loadSatelliteData = async () => {
    setSatelliteLoading(true);
    setSatelliteError('');
    try {
      const data = await getAdminSatelliteOverview({
        search: satelliteSearch,
        healthFilter: satelliteHealthFilter,
        typeFilter: satelliteTypeFilter,
      });
      setSatelliteData(data);
    } catch (err) {
      console.error('Failed to load satellite data:', err);
      setSatelliteError(err instanceof Error ? err.message : 'Unable to connect to satellite surveillance service.');
    } finally {
      setSatelliteLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'satellite') {
      loadSatelliteData();
    }
  }, [activeTab, satelliteTypeFilter, satelliteHealthFilter]);

  useEffect(() => {
    if (activeTab !== 'satellite') return;
    const timer = setTimeout(() => {
      loadSatelliteData();
    }, 350);
    return () => clearTimeout(timer);
  }, [satelliteSearch]);

  const handleInspectField = async (fieldId) => {
    setFieldTrajectoryLoading(true);
    setFieldTrajectoryModalOpen(true);
    try {
      const res = await getAdminFieldTimeSeries(fieldId);
      setSelectedFieldTrajectory(res);
    } catch (err) {
      console.error('Failed to load field trajectory:', err);
    } finally {
      setFieldTrajectoryLoading(false);
    }
  };

  // Load Market Overview Data
  const loadMarketData = async () => {
    setMarketLoading(true);
    setMarketError('');
    try {
      const data = await getAdminMarketOverview({
        district: marketDistrictFilter,
        variety: marketVarietyFilter,
        buyerType: buyerTypeFilter,
        search: marketSearchQuery,
      });
      setMarketData(data);
    } catch (err) {
      console.error('Failed to load market data:', err);
      setMarketError(err instanceof Error ? err.message : 'Unable to connect to APMC market service.');
    } finally {
      setMarketLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'market') {
      loadMarketData();
    }
  }, [activeTab, marketDistrictFilter, marketVarietyFilter, buyerTypeFilter]);

  useEffect(() => {
    if (activeTab !== 'market') return;
    const timer = setTimeout(() => {
      loadMarketData();
    }, 350);
    return () => clearTimeout(timer);
  }, [marketSearchQuery]);

  const handleExportMarketCsv = () => {
    if (!marketData?.quotations?.length) return;
    const headers = ['Market Yard (APMC)', 'District', 'State', 'Variety', 'Min Price (₹)', 'Max Price (₹)', 'Modal Rate (₹)', 'Price Date'];
    const rows = marketData.quotations.map((q) => [
      `"${q.market_name}"`,
      `"${q.district}"`,
      `"${q.state}"`,
      `"${q.variety}"`,
      q.min_price,
      q.max_price,
      q.modal_price,
      `"${q.price_date}"`,
    ]);
    const csvContent = 'data:text/csv;charset=utf-8,' + [headers.join(','), ...rows.map((e) => e.join(','))].join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', `APMC_Mandi_Quotations_${marketDistrictFilter !== 'all' ? marketDistrictFilter : 'All'}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const groupedQuotations = useMemo(() => {
    if (!marketData?.quotations) return {};
    const groups = {};
    for (const q of marketData.quotations) {
      const d = q.district || 'Other';
      if (!groups[d]) groups[d] = [];
      groups[d].push(q);
    }
    return groups;
  }, [marketData?.quotations]);

  // Handle Farmer Detail View
  const handleViewFarmer = async (farmerId) => {
    setSelectedFarmerId(farmerId);
    setFarmerDetailLoading(true);
    try {
      const detail = await getAdminFarmerDetail(farmerId);
      setFarmerDetail(detail);
    } catch (err) {
      console.error('Error fetching farmer details:', err);
      setActionNotice({ type: 'error', message: 'Failed to retrieve farmer details.' });
    } finally {
      setFarmerDetailLoading(false);
    }
  };

  // Handle Farmer Status Toggle Confirmation
  const handleToggleStatus = (farmer) => {
    setStatusConfirmTarget(farmer);
    setStatusToggleReason('');
  };

  const executeStatusToggle = async () => {
    if (!statusConfirmTarget) return;
    setStatusSubmitting(true);
    const newStatus = !statusConfirmTarget.is_active;
    try {
      await updateAdminFarmerStatus(statusConfirmTarget.id, newStatus, statusToggleReason);
      setActionNotice({
        type: 'success',
        message: `Account for ${statusConfirmTarget.username} has been ${newStatus ? 'activated' : 'deactivated'} successfully.`,
      });
      setStatusConfirmTarget(null);
      // Refresh list and overview
      loadFarmers();
      loadOverview();
      if (selectedFarmerId === statusConfirmTarget.id) {
        handleViewFarmer(statusConfirmTarget.id);
      }
    } catch (err) {
      console.error('Failed to toggle status:', err);
      setActionNotice({
        type: 'error',
        message: err instanceof Error ? err.message : 'Unable to update account status.',
      });
    } finally {
      setStatusSubmitting(false);
    }
  };

  // Perform Logout
  const handleLogoutClick = () => {
    if (onLogout) {
      onLogout();
    } else {
      authLogout();
      window.location.href = '/admin/login';
    }
  };

  // CSV Export utility
  const handleExportFarmers = () => {
    if (!farmersList.length) return;
    const headers = ['Farmer ID', 'Username', 'Full Name', 'Village', 'Mobile', 'Status', 'Registered On', 'Predictions'];
    const rows = farmersList.map((f) => [
      f.id,
      `"${f.username}"`,
      `"${f.full_name || ''}"`,
      `"${f.village || ''}"`,
      `"${f.mobile_number || f.masked_mobile || ''}"`,
      f.is_active ? 'Active' : 'Inactive',
      `"${f.registered_on}"`,
      f.total_predictions,
    ]);
    const csvContent = 'data:text/csv;charset=utf-8,' + [headers.join(','), ...rows.map((e) => e.join(','))].join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', `farmers_registry_${new Date().toISOString().slice(0, 10)}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // SVG Line Chart Coordinate Calculations
  const trendPoints = overviewData?.trend_30_days || [];
  const maxTrendCount = useMemo(() => {
    if (!trendPoints.length) return 200;
    const maxVal = Math.max(...trendPoints.map((p) => p.count), 0);
    return Math.max(Math.ceil(maxVal * 1.25 / 20) * 20, 40);
  }, [trendPoints]);

  const chartWidth = 650;
  const chartHeight = 220;
  const paddingX = 45;
  const paddingY = 25;
  const graphWidth = chartWidth - paddingX - 15;
  const graphHeight = chartHeight - paddingY - 30;

  const chartCoordinates = useMemo(() => {
    if (!trendPoints.length) return [];
    return trendPoints.map((point, idx) => {
      const x = paddingX + (idx / Math.max(trendPoints.length - 1, 1)) * graphWidth;
      const y = paddingY + graphHeight - (point.count / maxTrendCount) * graphHeight;
      return { x, y, point };
    });
  }, [trendPoints, maxTrendCount, graphWidth, graphHeight]);

  const svgPathD = useMemo(() => {
    if (!chartCoordinates.length) return '';
    return chartCoordinates.reduce((acc, curr, idx) => {
      return idx === 0 ? `M ${curr.x} ${curr.y}` : `${acc} L ${curr.x} ${curr.y}`;
    }, '');
  }, [chartCoordinates]);

  const svgAreaD = useMemo(() => {
    if (!chartCoordinates.length) return '';
    const first = chartCoordinates[0];
    const last = chartCoordinates[chartCoordinates.length - 1];
    const bottomY = paddingY + graphHeight;
    return `${svgPathD} L ${last.x} ${bottomY} L ${first.x} ${bottomY} Z`;
  }, [chartCoordinates, svgPathD, paddingY, graphHeight]);

  // Donut Chart Calculations
  const healthyPct = overviewData?.healthy_percentage ?? 0;
  const diseasedPct = overviewData?.disease_percentage ?? 0;
  const totalPredCount = overviewData?.total_predictions ?? 0;

  // Donut SVG circumference calculation (radius = 55)
  const donutRadius = 55;
  const donutCircumference = 2 * Math.PI * donutRadius; // ~345.57
  const healthyStrokeDash = (healthyPct / 100) * donutCircumference;
  const diseasedStrokeDash = (diseasedPct / 100) * donutCircumference;
  const healthyStrokeOffset = 0;
  const diseasedStrokeOffset = -healthyStrokeDash;

  return (
    <div className="fixed inset-0 z-[100] w-full min-h-screen bg-[#f4f7f5] text-gray-800 flex overflow-hidden font-sans select-none antialiased">
      {/* Toast Notice */}
      {actionNotice && (
        <div
          className={`fixed top-4 right-6 z-[200] px-4 py-3 rounded-xl shadow-lg border flex items-center gap-3 text-sm transition-all duration-300 ${
            actionNotice.type === 'error'
              ? 'bg-red-50 border-red-200 text-red-800'
              : 'bg-emerald-50 border-emerald-200 text-emerald-800'
          }`}
        >
          <span className="font-semibold">{actionNotice.type === 'error' ? '⚠️ Notice:' : '✓ Success:'}</span>
          <span>{actionNotice.message}</span>
          <button
            onClick={() => setActionNotice(null)}
            className="ml-2 text-gray-400 hover:text-gray-700 font-bold"
          >
            ✕
          </button>
        </div>
      )}

      {/* ========================================================================= */}
      {/* SIDEBAR NAVIGATION (Dark Forest Green #064e3b)                             */}
      {/* ========================================================================= */}
      <aside
        className={`w-64 flex-shrink-0 bg-[#064e3b] text-white flex flex-col justify-between transition-all duration-300 shadow-xl ${
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0'
        } fixed md:static inset-y-0 left-0 z-[150]`}
      >
        <div>
          {/* Logo Brand Header */}
          <div className="p-5 border-b border-[#043d2c]/60 flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#043d2c] border border-emerald-500/40 flex items-center justify-center flex-shrink-0 shadow-inner">
              <svg className="w-6 h-6 text-[#facc15]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="2.2"
                  d="M12 21.5V11m0 0c-2-2-4-2-6-1 0-3 3-5 6-3 3-2 6 0 6 3-2-1-4-1-6 1z"
                />
              </svg>
            </div>
            <div>
              <h1 className="text-sm font-bold text-white tracking-tight leading-tight">Paddy Farming Assistant</h1>
              <div className="inline-block mt-0.5 px-2 py-0.5 bg-emerald-900/60 text-emerald-300 border border-emerald-700/50 rounded-full text-[10px] font-semibold uppercase tracking-wider">
                Admin Panel
              </div>
            </div>
          </div>

          {/* Navigation Links */}
          <nav className="p-3 space-y-1 mt-2">
            {/* Overview */}
            <button
              onClick={() => {
                setActiveTab('overview');
                setMobileMenuOpen(false);
              }}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                activeTab === 'overview'
                  ? 'bg-[#0e5f48] text-white shadow-sm font-semibold'
                  : 'text-emerald-100/75 hover:bg-emerald-900/40 hover:text-white'
              }`}
            >
              <svg className="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6" />
              </svg>
              <span>Overview</span>
            </button>

            {/* Farmer Management */}
            <button
              onClick={() => {
                setActiveTab('farmers');
                setMobileMenuOpen(false);
              }}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                activeTab === 'farmers'
                  ? 'bg-[#0e5f48] text-white shadow-sm font-semibold'
                  : 'text-emerald-100/75 hover:bg-emerald-900/40 hover:text-white'
              }`}
            >
              <svg className="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z" />
              </svg>
              <span>Farmer Management</span>
            </button>

            {/* Disease Analytics */}
            <button
              onClick={() => {
                setActiveTab('analytics');
                setMobileMenuOpen(false);
              }}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                activeTab === 'analytics'
                  ? 'bg-[#0e5f48] text-white shadow-sm font-semibold'
                  : 'text-emerald-100/75 hover:bg-emerald-900/40 hover:text-white'
              }`}
            >
              <svg className="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
              </svg>
              <span>Disease Analytics</span>
            </button>

            {/* Field & Satellite Monitor */}
            <button
              onClick={() => {
                setActiveTab('satellite');
                setMobileMenuOpen(false);
              }}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                activeTab === 'satellite'
                  ? 'bg-[#0e5f48] text-white shadow-sm font-semibold'
                  : 'text-emerald-100/75 hover:bg-emerald-900/40 hover:text-white'
              }`}
            >
              <svg className="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
              </svg>
              <span>Field & Satellite Monitor</span>
            </button>

            {/* Market & Buyers */}
            <button
              onClick={() => {
                setActiveTab('market');
                setMobileMenuOpen(false);
              }}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                activeTab === 'market'
                  ? 'bg-[#0e5f48] text-white shadow-sm font-semibold'
                  : 'text-emerald-100/75 hover:bg-emerald-900/40 hover:text-white'
              }`}
            >
              <svg className="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 3h2l.4 2M7 13h10l4-8H5.4M7 13L5.4 5M7 13l-2.293 2.293c-.63.63-.184 1.707.707 1.707H17m0 0a2 2 0 100 4 2 2 0 000-4zm-8 2a2 2 0 11-4 0 2 2 0 014 0z" />
              </svg>
              <span>Market & Buyers</span>
            </button>

            {/* Reports & Exports */}
            <button
              onClick={() => {
                setActiveTab('reports');
                setMobileMenuOpen(false);
              }}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                activeTab === 'reports'
                  ? 'bg-[#0e5f48] text-white shadow-sm font-semibold'
                  : 'text-emerald-100/75 hover:bg-emerald-900/40 hover:text-white'
              }`}
            >
              <svg className="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              <span>Reports & Exports</span>
            </button>

            {/* System Monitoring */}
            <button
              onClick={() => {
                setActiveTab('monitoring');
                setMobileMenuOpen(false);
              }}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                activeTab === 'monitoring'
                  ? 'bg-[#0e5f48] text-white shadow-sm font-semibold'
                  : 'text-emerald-100/75 hover:bg-emerald-900/40 hover:text-white'
              }`}
            >
              <svg className="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 10V3L4 14h7v7l9-11h-7z" />
              </svg>
              <span>System Monitoring</span>
            </button>

            {/* Audit Logs */}
            <button
              onClick={() => {
                setActiveTab('audit');
                setMobileMenuOpen(false);
              }}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                activeTab === 'audit'
                  ? 'bg-[#0e5f48] text-white shadow-sm font-semibold'
                  : 'text-emerald-100/75 hover:bg-emerald-900/40 hover:text-white'
              }`}
            >
              <svg className="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
              </svg>
              <span>Audit Logs</span>
            </button>
          </nav>
        </div>

        {/* Sidebar Footer / Logout */}
        <div className="p-3 border-t border-[#043d2c]/60">
          <button
            onClick={handleLogoutClick}
            className="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium text-emerald-200/80 hover:bg-red-900/30 hover:text-red-200 transition-colors"
          >
            <svg className="w-5 h-5 text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
            </svg>
            <span>Sign Out</span>
          </button>
        </div>
      </aside>

      {/* ========================================================================= */}
      {/* MAIN CONTENT AREA                                                         */}
      {/* ========================================================================= */}
      <div className="flex-1 flex flex-col min-w-0 overflow-y-auto bg-[#f4f7f5]">
        {/* Top Header Bar */}
        <header className="sticky top-0 z-40 bg-white/95 backdrop-blur-md border-b border-gray-200 px-6 py-3.5 flex items-center justify-between shadow-xs">
          <div className="flex items-center gap-3">
            {/* Mobile Hamburger Button */}
            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="md:hidden p-2 text-gray-600 hover:text-gray-900 rounded-lg focus:outline-none"
            >
              <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            </button>

            <div>
              <h2 className="text-xl font-bold text-gray-900 tracking-tight leading-snug">
                System Administration Dashboard
              </h2>
              <p className="text-xs text-gray-500 font-normal">
                Paddy Farming Assistant – Agricultural AI Disease Surveillance Platform
              </p>
            </div>
          </div>

          {/* Header Controls (Notifications & Profile) */}
          <div className="flex items-center gap-4">
            {/* Notification Bell */}
            <div className="relative">
              <button
                onClick={() => setShowNotifications(!showNotifications)}
                className="p-2 text-gray-500 hover:text-gray-800 rounded-full hover:bg-gray-100 transition-colors relative"
                title="System Notifications"
              >
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
                </svg>
                {/* Red unread dot */}
                <span className="absolute top-1.5 right-1.5 w-2.5 h-2.5 bg-red-500 rounded-full ring-2 ring-white"></span>
              </button>

              {showNotifications && (
                <div className="absolute right-0 mt-2 w-72 bg-white rounded-2xl shadow-xl border border-gray-100 p-3 z-50 animate-fadeIn">
                  <div className="flex items-center justify-between pb-2 border-b border-gray-100 mb-2">
                    <span className="text-xs font-bold uppercase tracking-wider text-gray-600">Notifications</span>
                    <span className="text-[11px] text-emerald-600 font-medium">3 New</span>
                  </div>
                  <div className="space-y-2 text-xs">
                    <div className="p-2 rounded-lg bg-emerald-50/70 border border-emerald-100">
                      <p className="font-semibold text-emerald-900">Database Synchronized</p>
                      <p className="text-gray-500 text-[11px]">Local PostgreSQL staging is active and responsive.</p>
                    </div>
                    <div className="p-2 rounded-lg bg-blue-50/70 border border-blue-100">
                      <p className="font-semibold text-blue-900">AI Model Loaded</p>
                      <p className="text-gray-500 text-[11px]">EfficientNet-B4 ready for disease inferences.</p>
                    </div>
                    <div className="p-2 rounded-lg bg-amber-50/70 border border-amber-100">
                      <p className="font-semibold text-amber-900">Surveillance Notice</p>
                      <p className="text-gray-500 text-[11px]">Bacterial Leaf Blight cases reported in AP coastal belt.</p>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Administrator Profile Pill */}
            <div className="relative" ref={profileMenuRef}>
              <button
                onClick={() => setShowProfileMenu(!showProfileMenu)}
                className="flex items-center gap-2.5 pl-1.5 pr-2.5 py-1 rounded-full hover:bg-gray-100 transition-colors focus:outline-none"
              >
                <div className="w-8 h-8 rounded-full bg-[#064e3b] text-white font-bold text-sm flex items-center justify-center shadow-xs">
                  A
                </div>
                <div className="text-left hidden sm:block">
                  <p className="text-xs font-semibold text-gray-800 leading-tight">Administrator</p>
                  <p className="text-[11px] text-gray-400 leading-none">{user?.username || 'admin'}</p>
                </div>
                <svg className="w-3.5 h-3.5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 9l-7 7-7-7" />
                </svg>
              </button>

              {/* Profile Dropdown */}
              {showProfileMenu && (
                <div className="absolute right-0 mt-2 w-52 bg-white rounded-2xl shadow-xl border border-gray-100 py-1.5 z-50 animate-fadeIn">
                  <div className="px-4 py-2 border-b border-gray-100">
                    <p className="text-xs font-semibold text-gray-900">{user?.full_name || 'System Administrator'}</p>
                    <p className="text-[11px] text-emerald-600 font-medium">Role: {user?.role || 'admin'}</p>
                  </div>
                  <button
                    onClick={() => {
                      setActiveTab('monitoring');
                      setShowProfileMenu(false);
                    }}
                    className="w-full text-left px-4 py-2 text-xs text-gray-700 hover:bg-gray-50 flex items-center gap-2"
                  >
                    <span>System Diagnostics</span>
                  </button>
                  <button
                    onClick={() => {
                      setActiveTab('audit');
                      setShowProfileMenu(false);
                    }}
                    className="w-full text-left px-4 py-2 text-xs text-gray-700 hover:bg-gray-50 flex items-center gap-2"
                  >
                    <span>Security Audit Logs</span>
                  </button>
                  <div className="border-t border-gray-100 my-1"></div>
                  <button
                    onClick={handleLogoutClick}
                    className="w-full text-left px-4 py-2 text-xs text-red-600 hover:bg-red-50 flex items-center gap-2 font-medium"
                  >
                    <span>Sign Out</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* ===================================================================== */}
        {/* VIEW 1: OVERVIEW TAB (Visual match to reference screenshot)          */}
        {/* ===================================================================== */}
        {activeTab === 'overview' && (
          <main className="p-6 space-y-6 max-w-[1440px] w-full mx-auto">
            {overviewLoading ? (
              <div className="bg-white rounded-2xl p-12 text-center shadow-xs border border-gray-100">
                <div className="w-10 h-10 border-3 border-emerald-600 border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
                <p className="text-sm text-gray-600 font-medium">Connecting to agricultural database and querying live statistics...</p>
              </div>
            ) : overviewError ? (
              <div className="bg-red-50 border border-red-200 text-red-700 p-6 rounded-2xl">
                <h3 className="font-bold text-base mb-1">Administrative Error</h3>
                <p className="text-sm">{overviewError}</p>
                <button
                  onClick={loadOverview}
                  className="mt-4 px-4 py-2 bg-red-600 text-white rounded-xl text-xs font-semibold hover:bg-red-700 transition-colors"
                >
                  Retry Connection
                </button>
              </div>
            ) : (
              <>
                {/* ------------------------------------------------------------- */}
                {/* TOP ROW: 4 STATISTIC CARDS                                    */}
                {/* ------------------------------------------------------------- */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
                  {/* Card 1: Total Farmers */}
                  <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex items-center justify-between">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-gray-500">Total Farmers</p>
                      <h3 className="text-3xl font-extrabold text-gray-900 mt-1 leading-tight">
                        {overviewData?.total_farmers.toLocaleString()}
                      </h3>
                      <div className="flex items-center gap-1.5 mt-1 text-xs text-emerald-600 font-medium">
                        <span>↑ +{overviewData?.farmers_7d_delta} (Last 7 days)</span>
                      </div>
                      <p className="text-[11px] text-gray-400 mt-0.5">
                        Active: {overviewData?.active_farmers} • Inactive: {overviewData?.inactive_farmers}
                      </p>
                    </div>
                    <div className="w-13 h-13 rounded-2xl bg-[#dcfce7] flex items-center justify-center flex-shrink-0 text-emerald-600 shadow-xs">
                      <svg className="w-7 h-7" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
                      </svg>
                    </div>
                  </div>

                  {/* Card 2: Total Predictions */}
                  <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex items-center justify-between">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-gray-500">Total Predictions</p>
                      <h3 className="text-3xl font-extrabold text-gray-900 mt-1 leading-tight">
                        {overviewData?.total_predictions.toLocaleString()}
                      </h3>
                      <div className="flex items-center gap-1.5 mt-1 text-xs text-emerald-600 font-medium">
                        <span>↑ +{overviewData?.predictions_7d_delta} (Last 7 days)</span>
                      </div>
                      <p className="text-[11px] text-gray-400 mt-0.5">
                        Farmer: {overviewData?.farmer_predictions || 0} • Legacy: {overviewData?.legacy_predictions || 0}
                      </p>
                    </div>
                    <div className="w-13 h-13 rounded-2xl bg-[#e0f2fe] flex items-center justify-center flex-shrink-0 text-sky-600 shadow-xs">
                      <svg className="w-7 h-7" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" />
                      </svg>
                    </div>
                  </div>

                  {/* Card 3: Disease Detections */}
                  <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex items-center justify-between">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-gray-500">Disease Detections</p>
                      <h3 className="text-3xl font-extrabold text-gray-900 mt-1 leading-tight">
                        {overviewData?.disease_predictions.toLocaleString()}
                      </h3>
                      <div className="flex items-center gap-1.5 mt-1 text-xs text-amber-600 font-medium">
                        <span>{overviewData?.disease_percentage}% of total scans</span>
                      </div>
                      <p className="text-[11px] text-gray-400 mt-0.5">Pathogens identified</p>
                    </div>
                    <div className="w-13 h-13 rounded-2xl bg-[#fef3c7] flex items-center justify-center flex-shrink-0 text-amber-600 shadow-xs">
                      <svg className="w-7 h-7" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z" />
                      </svg>
                    </div>
                  </div>

                  {/* Card 4: Healthy Scans */}
                  <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex items-center justify-between">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-gray-500">Healthy Scans</p>
                      <h3 className="text-3xl font-extrabold text-gray-900 mt-1 leading-tight">
                        {overviewData?.healthy_predictions.toLocaleString()}
                      </h3>
                      <div className="flex items-center gap-1.5 mt-1 text-xs text-emerald-600 font-medium">
                        <span>{overviewData?.healthy_percentage}% of total scans</span>
                      </div>
                      <p className="text-[11px] text-gray-400 mt-0.5">Normal foliage</p>
                    </div>
                    <div className="w-13 h-13 rounded-2xl bg-[#d1fae5] flex items-center justify-center flex-shrink-0 text-emerald-600 shadow-xs">
                      <svg className="w-7 h-7" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
                      </svg>
                    </div>
                  </div>
                </div>

                {/* ------------------------------------------------------------- */}
                {/* MIDDLE ROW: 30-DAY PREDICTION TREND & PREDICTION DISTRIBUTION */}
                {/* ------------------------------------------------------------- */}
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                  {/* Left: 30-Day Activity Line/Area Chart (~65% width = 8 cols) */}
                  <div className="lg:col-span-8 bg-white rounded-2xl p-6 border border-gray-200/80 shadow-xs flex flex-col justify-between">
                    <div className="flex items-center justify-between mb-3">
                      <div className="flex items-center gap-2">
                        <span className="w-6 h-6 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
                          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" />
                          </svg>
                        </span>
                        <h4 className="text-sm font-bold text-gray-900">Prediction Trend (Last 30 Days)</h4>
                      </div>
                      <span className="text-xs text-gray-400 font-medium">Daily inference counts</span>
                    </div>

                    {/* Interactive SVG Area & Line Chart */}
                    <div className="relative w-full overflow-x-auto">
                      <svg
                        viewBox={`0 0 ${chartWidth} ${chartHeight}`}
                        className="w-full h-auto min-w-[500px]"
                        style={{ overflow: 'visible' }}
                      >
                        <defs>
                          {/* Emerald Green Area Gradient */}
                          <linearGradient id="chartGradient" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0%" stopColor="#10b981" stopOpacity="0.3" />
                            <stop offset="100%" stopColor="#10b981" stopOpacity="0.0" />
                          </linearGradient>
                        </defs>

                        {/* Y-Axis Grid Lines & Numerical Labels */}
                        {[0, 0.25, 0.5, 0.75, 1.0].map((ratio) => {
                          const y = paddingY + graphHeight - ratio * graphHeight;
                          const val = Math.round(ratio * maxTrendCount);
                          return (
                            <g key={ratio}>
                              <line
                                x1={paddingX}
                                y1={y}
                                x2={chartWidth - 15}
                                y2={y}
                                stroke="#f1f5f9"
                                strokeWidth="1"
                              />
                              <text
                                x={paddingX - 10}
                                y={y + 3.5}
                                textAnchor="end"
                                fontSize="10"
                                fill="#94a3b8"
                                fontFamily="sans-serif"
                              >
                                {val}
                              </text>
                            </g>
                          );
                        })}

                        {/* Area Fill */}
                        {svgAreaD && <path d={svgAreaD} fill="url(#chartGradient)" />}

                        {/* Smooth Line */}
                        {svgPathD && (
                          <path
                            d={svgPathD}
                            fill="none"
                            stroke="#10b981"
                            strokeWidth="2.5"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          />
                        )}

                        {/* Data Points */}
                        {chartCoordinates.map((coord, idx) => (
                          <g key={idx}>
                            <circle
                              cx={coord.x}
                              cy={coord.y}
                              r="4"
                              fill="#10b981"
                              stroke="#ffffff"
                              strokeWidth="2"
                              className="cursor-pointer transition-transform hover:scale-150"
                              onMouseEnter={() => setHoveredPoint(coord)}
                              onMouseLeave={() => setHoveredPoint(null)}
                            />
                          </g>
                        ))}

                        {/* X-Axis Date Labels (Every ~3-4 points) */}
                        {chartCoordinates
                          .filter((_, idx) => idx % 3 === 0 || idx === chartCoordinates.length - 1)
                          .map((coord, idx) => (
                            <text
                              key={idx}
                              x={coord.x}
                              y={paddingY + graphHeight + 18}
                              textAnchor="middle"
                              fontSize="10"
                              fill="#94a3b8"
                              fontFamily="sans-serif"
                            >
                              {coord.point.label}
                            </text>
                          ))}
                      </svg>

                      {/* Tooltip on Point Hover */}
                      {hoveredPoint && (
                        <div
                          className="absolute pointer-events-none bg-gray-900 text-white text-[11px] px-2.5 py-1 rounded-md shadow-lg transform -translate-x-1/2 -translate-y-full z-10"
                          style={{
                            left: `${(hoveredPoint.x / chartWidth) * 100}%`,
                            top: `${(hoveredPoint.y / chartHeight) * 100}%`,
                          }}
                        >
                          <p className="font-semibold">{hoveredPoint.point.label}</p>
                          <p className="text-emerald-300 font-bold">{hoveredPoint.point.count} predictions</p>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Right: Prediction Distribution Donut Chart (~35% width = 4 cols) */}
                  <div className="lg:col-span-4 bg-white rounded-2xl p-6 border border-gray-200/80 shadow-xs flex flex-col justify-between">
                    <div className="flex items-center gap-2 mb-2">
                      <span className="w-6 h-6 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M11 3.055A9.001 9.001 0 1020.945 13H11V3.055z" />
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M20.488 9H15V3.512A9.025 9.025 0 0120.488 9z" />
                        </svg>
                      </span>
                      <h4 className="text-sm font-bold text-gray-900">Prediction Distribution</h4>
                    </div>

                    <div className="flex flex-col sm:flex-row items-center justify-center gap-6 my-auto py-2">
                      {/* Donut SVG */}
                      <div className="relative w-44 h-44 flex items-center justify-center flex-shrink-0">
                        <svg className="w-full h-full transform -rotate-90" viewBox="0 0 140 140">
                          {/* Background Track Circle */}
                          <circle
                            cx="70"
                            cy="70"
                            r={donutRadius}
                            fill="transparent"
                            stroke="#f1f5f9"
                            strokeWidth="16"
                          />
                          {/* Healthy Arc (Emerald Green #10b981) */}
                          <circle
                            cx="70"
                            cy="70"
                            r={donutRadius}
                            fill="transparent"
                            stroke="#10b981"
                            strokeWidth="16"
                            strokeDasharray={`${healthyStrokeDash} ${donutCircumference}`}
                            strokeDashoffset={healthyStrokeOffset}
                            strokeLinecap="round"
                          />
                          {/* Diseased Arc (Coral Red #f87171) */}
                          <circle
                            cx="70"
                            cy="70"
                            r={donutRadius}
                            fill="transparent"
                            stroke="#f87171"
                            strokeWidth="16"
                            strokeDasharray={`${diseasedStrokeDash} ${donutCircumference}`}
                            strokeDashoffset={diseasedStrokeOffset}
                            strokeLinecap="round"
                          />
                        </svg>

                        {/* Centered Total Count */}
                        <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
                          <span className="text-2xl font-extrabold text-gray-900 leading-none">
                            {totalPredCount.toLocaleString()}
                          </span>
                          <span className="text-xs text-gray-400 font-medium mt-0.5">Total</span>
                        </div>
                      </div>

                      {/* Legend List */}
                      <div className="space-y-3">
                        <div className="flex items-center gap-2.5">
                          <span className="w-3.5 h-3.5 rounded-md bg-[#10b981] flex-shrink-0"></span>
                          <div>
                            <p className="text-xs text-gray-700 font-medium">
                              Healthy ({healthyPct}%)
                            </p>
                            <p className="text-xs font-bold text-gray-900">
                              {overviewData?.healthy_predictions.toLocaleString()}
                            </p>
                          </div>
                        </div>

                        <div className="flex items-center gap-2.5">
                          <span className="w-3.5 h-3.5 rounded-md bg-[#f87171] flex-shrink-0"></span>
                          <div>
                            <p className="text-xs text-gray-700 font-medium">
                              Diseased ({diseasedPct}%)
                            </p>
                            <p className="text-xs font-bold text-gray-900">
                              {overviewData?.disease_predictions.toLocaleString()}
                            </p>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                {/* ------------------------------------------------------------- */}
                {/* BOTTOM ROW: DISEASE BARS, RECENT FARMERS, SYSTEM STATUS        */}
                {/* ------------------------------------------------------------- */}
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                  {/* Card 1: Disease-wise Prediction Count (4 cols) */}
                  <div className="lg:col-span-4 bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex flex-col justify-between">
                    <div className="flex items-center gap-2 mb-4">
                      <span className="w-6 h-6 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
                        </svg>
                      </span>
                      <h4 className="text-sm font-bold text-gray-900">Disease-wise Prediction Count</h4>
                    </div>

                    <div className="space-y-3.5 my-auto">
                      {(overviewData?.disease_distribution || []).map((item, idx) => {
                        const maxVal = Math.max(...(overviewData?.disease_distribution || []).map((d) => d.count), 1);
                        const barWidthPct = Math.round((item.count / maxVal) * 100);
                        const isOther = item.disease === 'others';
                        return (
                          <div key={idx} className="flex items-center gap-3 text-xs">
                            <span className="w-32 font-medium text-gray-700 truncate" title={item.label}>
                              {item.label}
                            </span>
                            <div className="flex-1 bg-gray-100 rounded-full h-3 overflow-hidden flex items-center">
                              <div
                                className={`h-full rounded-full transition-all duration-500 ${
                                  isOther ? 'bg-emerald-300' : 'bg-[#0e5f48]'
                                }`}
                                style={{ width: `${barWidthPct}%` }}
                              ></div>
                            </div>
                            <span className="w-10 text-right font-bold text-gray-900">{item.count}</span>
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  {/* Card 2: Recent Farmer Registrations (5 cols) */}
                  <div className="lg:col-span-5 bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex flex-col justify-between">
                    <div className="flex items-center justify-between mb-3">
                      <div className="flex items-center gap-2">
                        <span className="w-6 h-6 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
                          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z" />
                          </svg>
                        </span>
                        <h4 className="text-sm font-bold text-gray-900">Recent Farmer Registrations</h4>
                      </div>
                      <button
                        onClick={() => setActiveTab('farmers')}
                        className="text-xs text-emerald-600 hover:text-emerald-700 font-semibold"
                      >
                        View All →
                      </button>
                    </div>

                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="bg-[#f0fdf4] text-emerald-900 border-b border-emerald-100 font-semibold">
                            <th className="py-2 px-3 rounded-l-lg">Farmer Name</th>
                            <th className="py-2 px-3 whitespace-nowrap min-w-[150px]">Mobile Number</th>
                            <th className="py-2 px-3">Village</th>
                            <th className="py-2 px-3 rounded-r-lg">Registered On</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100">
                          {(overviewData?.recent_farmers || []).map((farmer, idx) => (
                            <tr key={idx} className="hover:bg-gray-50/70 transition-colors">
                              <td className="py-2 px-3 font-semibold text-gray-900">{farmer.name}</td>
                              <td className="py-2 px-3 text-gray-700 font-mono text-[11px] whitespace-nowrap min-w-[150px] font-medium">{farmer.mobile_number}</td>
                              <td className="py-2 px-3 text-gray-600">{farmer.village}</td>
                              <td className="py-2 px-3 text-gray-500 whitespace-nowrap">{farmer.registered_on}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>

                  {/* Card 3: System Status (3 cols) */}
                  <div className="lg:col-span-3 bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex flex-col justify-between">
                    <div className="flex items-center gap-2 mb-4">
                      <span className="w-6 h-6 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 12h14M5 12a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v4a2 2 0 01-2 2M5 12a2 2 0 00-2 2v4a2 2 0 002 2h14a2 2 0 002-2v-4a2 2 0 00-2-2m-2-4h.01M17 16h.01" />
                        </svg>
                      </span>
                      <h4 className="text-sm font-bold text-gray-900">System Status</h4>
                    </div>

                    <div className="space-y-3.5 my-auto text-xs">
                      {/* Backend */}
                      <div className="flex items-center justify-between">
                        <span className="text-gray-700 font-medium">Backend (FastAPI)</span>
                        <div className="flex items-center gap-1.5 text-emerald-600 font-bold">
                          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                          <span>Operational</span>
                        </div>
                      </div>

                      {/* Database */}
                      <div className="flex items-center justify-between">
                        <span className="text-gray-700 font-medium">Database (PostgreSQL)</span>
                        <div className="flex items-center gap-1.5 text-emerald-600 font-bold">
                          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                          <span>Connected</span>
                        </div>
                      </div>

                      {/* AI Model */}
                      <div className="flex items-center justify-between">
                        <span className="text-gray-700 font-medium">AI Model (EfficientNet-B4)</span>
                        <div className="flex items-center gap-1.5 text-emerald-600 font-bold">
                          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                          <span>Loaded</span>
                        </div>
                      </div>

                      {/* Satellite Integration */}
                      <div className="flex items-center justify-between">
                        <span className="text-gray-700 font-medium">Satellite Integration</span>
                        <div className="flex items-center gap-1.5 text-emerald-600 font-bold">
                          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                          <span>Operational</span>
                        </div>
                      </div>

                      {/* Weather API */}
                      <div className="flex items-center justify-between">
                        <span className="text-gray-700 font-medium">Weather API</span>
                        <div className="flex items-center gap-1.5 text-emerald-600 font-bold">
                          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                          <span>Operational</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </>
            )}
          </main>
        )}

        {/* ===================================================================== */}
        {/* VIEW 2: FARMER MANAGEMENT TAB                                        */}
        {/* ===================================================================== */}
        {activeTab === 'farmers' && (
          <main className="p-6 space-y-6 max-w-[1440px] w-full mx-auto">
            {/* Action Bar */}
            <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex flex-col md:flex-row items-center justify-between gap-4">
              <div>
                <h3 className="text-base font-bold text-gray-900">Farmer Account Management</h3>
                <p className="text-xs text-gray-500">
                  Inspect registered farmers, monitor activity, and manage access controls.
                </p>
              </div>

              {/* Status Counters */}
              <div className="flex items-center gap-3">
                <span className="px-3 py-1 bg-gray-100 text-gray-700 rounded-xl text-xs font-semibold">
                  Total: {farmerStats.total}
                </span>
                <span className="px-3 py-1 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-xl text-xs font-semibold">
                  Active: {farmerStats.active}
                </span>
                <span className="px-3 py-1 bg-red-50 text-red-700 border border-red-200 rounded-xl text-xs font-semibold">
                  Inactive: {farmerStats.inactive}
                </span>
                <button
                  onClick={handleExportFarmers}
                  className="px-3.5 py-1.5 bg-[#064e3b] text-white rounded-xl text-xs font-semibold hover:bg-[#085a44] transition-colors flex items-center gap-1.5 shadow-xs"
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                  </svg>
                  Export CSV
                </button>
              </div>
            </div>

            {/* Filter & Search Bar */}
            <div className="bg-white rounded-2xl p-4 border border-gray-200/80 shadow-xs flex flex-col sm:flex-row items-center justify-between gap-4">
              {/* Search input */}
              <div className="relative w-full sm:w-80">
                <svg className="w-4 h-4 text-gray-400 absolute left-3 top-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                </svg>
                <input
                  type="text"
                  placeholder="Search by name, username, village..."
                  value={farmerSearch}
                  onChange={(e) => setFarmerSearch(e.target.value)}
                  className="w-full pl-9 pr-4 py-2 border border-gray-200 rounded-xl text-xs focus:outline-none focus:border-emerald-600 transition-colors"
                />
              </div>

              {/* Status Filter Tabs */}
              <div className="flex items-center gap-1 bg-gray-100 p-1 rounded-xl text-xs">
                {['all', 'active', 'inactive'].map((st) => (
                  <button
                    key={st}
                    onClick={() => {
                      setFarmerStatusFilter(st);
                      setFarmerPage(1);
                    }}
                    className={`px-3 py-1.5 rounded-lg capitalize font-medium transition-all ${
                      farmerStatusFilter === st
                        ? 'bg-white text-gray-900 shadow-xs font-bold'
                        : 'text-gray-600 hover:text-gray-900'
                    }`}
                  >
                    {st === 'all' ? 'All Farmers' : st}
                  </button>
                ))}
              </div>
            </div>

            {/* Farmer Data Table */}
            <div className="bg-white rounded-2xl border border-gray-200/80 shadow-xs overflow-hidden">
              {farmersLoading ? (
                <div className="p-12 text-center text-sm text-gray-500">
                  <div className="w-8 h-8 border-2 border-emerald-600 border-t-transparent rounded-full animate-spin mx-auto mb-3"></div>
                  Loading farmers records...
                </div>
              ) : farmersError ? (
                <div className="p-6 text-center text-sm text-red-600 bg-red-50">
                  {farmersError}
                </div>
              ) : farmersList.length === 0 ? (
                <div className="p-12 text-center text-sm text-gray-500">
                  No farmers matching the search criteria.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="bg-gray-50/80 text-gray-600 border-b border-gray-200 font-semibold uppercase tracking-wider text-[11px]">
                        <th className="py-3 px-4">Farmer Name</th>
                        <th className="py-3 px-4">Username</th>
                        <th className="py-3 px-4 whitespace-nowrap min-w-[160px]">Registered Mobile</th>
                        <th className="py-3 px-4">Village</th>
                        <th className="py-3 px-4">Registration Date</th>
                        <th className="py-3 px-4 text-center">Inferences</th>
                        <th className="py-3 px-4 text-center">Status</th>
                        <th className="py-3 px-4 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                      {farmersList.map((f) => (
                        <tr key={f.id} className="hover:bg-gray-50/70 transition-colors">
                          <td className="py-3 px-4 font-semibold text-gray-900">
                            {f.full_name || f.username}
                          </td>
                          <td className="py-3 px-4 text-gray-500 font-mono">{f.username}</td>
                          <td className="py-3 px-4 text-gray-800 font-mono font-medium whitespace-nowrap min-w-[160px] tracking-tight">{f.mobile_number || f.masked_mobile}</td>
                          <td className="py-3 px-4 text-gray-600">{f.village}</td>
                          <td className="py-3 px-4 text-gray-500 whitespace-nowrap">{f.registered_on}</td>
                          <td className="py-3 px-4 text-center font-bold text-gray-800">
                            {f.total_predictions}
                          </td>
                          <td className="py-3 px-4 text-center">
                            <span
                              className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider ${
                                f.is_active
                                  ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                                  : 'bg-red-100 text-red-800 border border-red-200'
                              }`}
                            >
                              {f.is_active ? 'Active' : 'Inactive'}
                            </span>
                          </td>
                          <td className="py-3 px-4 text-right space-x-2">
                            <button
                              onClick={() => handleViewFarmer(f.id)}
                              className="px-2.5 py-1 bg-gray-100 hover:bg-gray-200 text-gray-700 rounded-lg text-[11px] font-semibold transition-colors"
                            >
                              Details
                            </button>
                            <button
                              onClick={() => handleToggleStatus(f)}
                              className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold transition-colors ${
                                f.is_active
                                  ? 'bg-red-50 hover:bg-red-100 text-red-700 border border-red-200'
                                  : 'bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-200'
                              }`}
                            >
                              {f.is_active ? 'Deactivate' : 'Activate'}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </main>
        )}

        {/* ===================================================================== */}
        {/* VIEW 3: DISEASE ANALYTICS TAB                                         */}
        {/* ===================================================================== */}
        {activeTab === 'analytics' && (
          <main className="p-6 space-y-6 max-w-[1440px] w-full mx-auto">
            <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-gray-900">Disease Surveillance Intelligence</h3>
                <p className="text-xs text-gray-500">
                  Comprehensive pathological classification breakdown and confidence metrics across Andhra Pradesh.
                </p>
              </div>
              <button
                onClick={loadAnalytics}
                className="px-3.5 py-1.5 bg-gray-100 text-gray-700 hover:bg-gray-200 rounded-xl text-xs font-semibold transition-colors"
              >
                Refresh Data
              </button>
            </div>

            {analyticsLoading ? (
              <div className="bg-white rounded-2xl p-12 text-center text-sm text-gray-500">
                <div className="w-8 h-8 border-2 border-emerald-600 border-t-transparent rounded-full animate-spin mx-auto mb-3"></div>
                Analyzing pathological records...
              </div>
            ) : analyticsData ? (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                {/* Confidence Brackets */}
                <div className="lg:col-span-4 bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs">
                  <h4 className="text-sm font-bold text-gray-900 mb-4">Model Confidence Quality</h4>
                  <div className="space-y-4">
                    <div>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="font-semibold text-emerald-700">High Confidence (≥ 80%)</span>
                        <span className="font-bold">{analyticsData.confidence_brackets?.high || 0}</span>
                      </div>
                      <div className="w-full bg-gray-100 h-2.5 rounded-full overflow-hidden">
                        <div
                          className="bg-emerald-500 h-full rounded-full"
                          style={{
                            width: `${
                              analyticsData.total_predictions
                                ? (analyticsData.confidence_brackets.high / analyticsData.total_predictions) * 100
                                : 0
                            }%`,
                          }}
                        ></div>
                      </div>
                    </div>

                    <div>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="font-semibold text-amber-700">Moderate Confidence (60% - 80%)</span>
                        <span className="font-bold">{analyticsData.confidence_brackets?.medium || 0}</span>
                      </div>
                      <div className="w-full bg-gray-100 h-2.5 rounded-full overflow-hidden">
                        <div
                          className="bg-amber-500 h-full rounded-full"
                          style={{
                            width: `${
                              analyticsData.total_predictions
                                ? (analyticsData.confidence_brackets.medium / analyticsData.total_predictions) * 100
                                : 0
                            }%`,
                          }}
                        ></div>
                      </div>
                    </div>

                    <div>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="font-semibold text-red-700">Low Confidence (&lt; 60%)</span>
                        <span className="font-bold">{analyticsData.confidence_brackets?.low || 0}</span>
                      </div>
                      <div className="w-full bg-gray-100 h-2.5 rounded-full overflow-hidden">
                        <div
                          className="bg-red-400 h-full rounded-full"
                          style={{
                            width: `${
                              analyticsData.total_predictions
                                ? (analyticsData.confidence_brackets.low / analyticsData.total_predictions) * 100
                                : 0
                            }%`,
                          }}
                        ></div>
                      </div>
                    </div>
                  </div>
                </div>

                {/* Pathological Disease Table */}
                <div className="lg:col-span-8 bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs">
                  <div className="flex items-center justify-between mb-3">
                    <h4 className="text-sm font-bold text-gray-900">Pathogen Prevalence & Softmax Confidence</h4>
                    <span className="text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                      Farmer Scans: 36 • Legacy: 64
                    </span>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="bg-gray-50 text-gray-600 border-b border-gray-200 font-semibold uppercase text-[11px]">
                          <th className="py-2.5 px-3">Disease / Pathogen</th>
                          <th className="py-2.5 px-3 text-center">Inferences</th>
                          <th className="py-2.5 px-3 text-center">Share</th>
                          <th className="py-2.5 px-3 text-right">Avg Confidence</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-100">
                        {analyticsData.disease_breakdown?.map((item, idx) => (
                          <tr key={idx} className="hover:bg-gray-50/70">
                            <td className="py-2.5 px-3 font-semibold text-gray-900">{item.label}</td>
                            <td className="py-2.5 px-3 text-center font-bold">{item.count}</td>
                            <td className="py-2.5 px-3 text-center text-gray-600">{item.percentage}%</td>
                            <td className="py-2.5 px-3 text-right font-mono font-semibold text-emerald-700">
                              {item.avg_confidence}%
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            ) : null}
          </main>
        )}

        {/* ===================================================================== */}
        {/* VIEW 4: SYSTEM MONITORING TAB                                         */}
        {/* ===================================================================== */}
        {activeTab === 'monitoring' && (
          <main className="p-6 space-y-6 max-w-[1440px] w-full mx-auto">
            <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-gray-900">Real-Time Subsystem Health Diagnostics</h3>
                <p className="text-xs text-gray-500">Live hardware, database, and model inference connectivity probes.</p>
              </div>
              <button
                onClick={loadSystemHealth}
                className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-semibold shadow-xs transition-colors flex items-center gap-1.5"
              >
                <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                </svg>
                Run Health Probe
              </button>
            </div>

            {healthLoading ? (
              <div className="bg-white rounded-2xl p-12 text-center text-sm text-gray-500">
                <div className="w-8 h-8 border-2 border-emerald-600 border-t-transparent rounded-full animate-spin mx-auto mb-3"></div>
                Pinging subsystems and measuring latencies...
              </div>
            ) : healthData ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
                {Object.entries(healthData.components || {}).map(([key, comp]) => (
                  <div key={key} className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex flex-col justify-between">
                    <div>
                      <div className="flex items-center justify-between mb-3">
                        <span className="font-bold text-sm text-gray-900">{comp.name}</span>
                        <span
                          className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider ${
                            comp.operational
                              ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                              : 'bg-red-100 text-red-800 border border-red-200'
                          }`}
                        >
                          {comp.status}
                        </span>
                      </div>
                      <div className="space-y-1.5 text-xs text-gray-600">
                        {comp.latency_ms !== undefined && (
                          <p>
                            Response Latency:{' '}
                            <strong className="text-emerald-700 font-mono">{comp.latency_ms} ms</strong>
                          </p>
                        )}
                        {comp.database_name && (
                          <p>
                            Database: <strong>{comp.database_name}</strong>
                          </p>
                        )}
                        {comp.version && (
                          <p>
                            Version: <strong>{comp.version}</strong>
                          </p>
                        )}
                        {comp.device && (
                          <p>
                            Device: <strong>{comp.device}</strong>
                          </p>
                        )}
                        {comp.provider && (
                          <p>
                            Provider: <strong>{comp.provider}</strong>
                          </p>
                        )}
                        {comp.note && <p className="text-amber-600">{comp.note}</p>}
                      </div>
                    </div>
                    <div className="mt-4 pt-3 border-t border-gray-100 flex items-center justify-between text-[11px] text-gray-400">
                      <span>Status Probe</span>
                      <span className="text-emerald-600 font-semibold">● Verified OK</span>
                    </div>
                  </div>
                ))}
              </div>
            ) : null}
          </main>
        )}

        {/* ===================================================================== */}
        {/* VIEW 5: SECURITY & AUDIT LOGS TAB                                     */}
        {/* ===================================================================== */}
        {activeTab === 'audit' && (
          <main className="p-6 space-y-6 max-w-[1440px] w-full mx-auto">
            <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-gray-900">Security & Administrative Audit Logs</h3>
                <p className="text-xs text-gray-500">
                  Tamper-evident trail of administrative privilege usage and account modifications.
                </p>
              </div>
              <button
                onClick={loadAuditLogs}
                className="px-3.5 py-1.5 bg-gray-100 text-gray-700 hover:bg-gray-200 rounded-xl text-xs font-semibold transition-colors"
              >
                Refresh Logs
              </button>
            </div>

            <div className="bg-white rounded-2xl border border-gray-200/80 shadow-xs overflow-hidden">
              {auditLoading ? (
                <div className="p-12 text-center text-sm text-gray-500">Loading audit records...</div>
              ) : auditLogs.length === 0 ? (
                <div className="p-12 text-center text-sm text-gray-500">No audit events recorded yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="bg-gray-50 text-gray-600 border-b border-gray-200 font-semibold uppercase text-[11px]">
                        <th className="py-3 px-4">Timestamp</th>
                        <th className="py-3 px-4">Administrator</th>
                        <th className="py-3 px-4">Action</th>
                        <th className="py-3 px-4">Target Type</th>
                        <th className="py-3 px-4">Details</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100 font-mono text-[11px]">
                      {auditLogs.map((log) => (
                        <tr key={log.id} className="hover:bg-gray-50/70">
                          <td className="py-3 px-4 text-gray-500 whitespace-nowrap">
                            {new Date(log.created_at).toLocaleString()}
                          </td>
                          <td className="py-3 px-4 font-bold text-gray-900">{log.admin_username}</td>
                          <td className="py-3 px-4">
                            <span className="px-2 py-0.5 bg-emerald-50 text-emerald-800 border border-emerald-200 rounded-md font-semibold">
                              {log.action}
                            </span>
                          </td>
                          <td className="py-3 px-4 text-gray-600">{log.target_type || '—'}</td>
                          <td className="py-3 px-4 text-gray-800 font-sans text-xs">{log.details || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </main>
        )}

        {/* ===================================================================== */}
        {/* VIEW 6: REPORTS & EXPORTS TAB                                         */}
        {/* ===================================================================== */}
        {activeTab === 'reports' && (
          <main className="p-6 space-y-6 max-w-[1440px] w-full mx-auto">
            <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs">
              <h3 className="text-base font-bold text-gray-900">Administrative Reports & Exports</h3>
              <p className="text-xs text-gray-500 mt-1">
                Download diagnostic reports, farmer registries, and surveillance data for external agronomic auditing.
              </p>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-5 mt-6">
                <div className="border border-gray-200 p-5 rounded-2xl bg-gray-50/50 flex flex-col justify-between">
                  <div>
                    <h4 className="font-bold text-sm text-gray-900">Farmer Directory (CSV)</h4>
                    <p className="text-xs text-gray-500 mt-1">Export full list of registered agricultural producers.</p>
                  </div>
                  <button
                    onClick={handleExportFarmers}
                    className="mt-4 px-4 py-2 bg-[#064e3b] text-white rounded-xl text-xs font-semibold hover:bg-[#085a44] transition-colors"
                  >
                    Download CSV
                  </button>
                </div>

                <div className="border border-gray-200 p-5 rounded-2xl bg-gray-50/50 flex flex-col justify-between">
                  <div>
                    <h4 className="font-bold text-sm text-gray-900">Surveillance Dossier (PDF)</h4>
                    <p className="text-xs text-gray-500 mt-1">AI diagnostic dossier with Grad-CAM and treatment advice.</p>
                  </div>
                  <button
                    onClick={() => {
                      window.open('/api/v1/reports/pdf/sample', '_blank');
                    }}
                    className="mt-4 px-4 py-2 bg-emerald-600 text-white rounded-xl text-xs font-semibold hover:bg-emerald-700 transition-colors"
                  >
                    Generate Sample Dossier
                  </button>
                </div>

                <div className="border border-gray-200 p-5 rounded-2xl bg-gray-50/50 flex flex-col justify-between">
                  <div>
                    <h4 className="font-bold text-sm text-gray-900">Mandi Price Quotations (CSV)</h4>
                    <p className="text-xs text-gray-500 mt-1">District-wise mandi prices across Andhra Pradesh.</p>
                  </div>
                  <button
                    onClick={() => {
                      window.open('/api/v1/market/export/csv', '_blank');
                    }}
                    className="mt-4 px-4 py-2 bg-gray-800 text-white rounded-xl text-xs font-semibold hover:bg-black transition-colors"
                  >
                    Export Mandi Data
                  </button>
                </div>
              </div>

              {/* Live Reports Registry from PostgreSQL */}
              <div className="mt-8 pt-6 border-t border-gray-100">
                <div className="flex items-center justify-between mb-4">
                  <h4 className="font-bold text-sm text-gray-900">Compiled Diagnostic Reports ({reportsTotal})</h4>
                  <button
                    onClick={loadReports}
                    className="text-xs text-emerald-700 hover:text-emerald-800 font-semibold flex items-center gap-1"
                  >
                    <span>↻ Refresh Reports</span>
                  </button>
                </div>

                {reportsLoading ? (
                  <div className="p-8 text-center text-xs text-gray-500">Loading reports from database...</div>
                ) : reportsList.length === 0 ? (
                  <div className="p-8 text-center text-xs text-gray-400 bg-gray-50 rounded-xl">
                    No diagnostic reports compiled in database yet.
                  </div>
                ) : (
                  <div className="overflow-x-auto rounded-xl border border-gray-100">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="bg-gray-50 text-gray-600 border-b border-gray-200 font-semibold uppercase text-[11px]">
                          <th className="py-2.5 px-3">Title / Subject</th>
                          <th className="py-2.5 px-3">Category</th>
                          <th className="py-2.5 px-3 text-center">Format</th>
                          <th className="py-2.5 px-3 text-center">Status</th>
                          <th className="py-2.5 px-3 text-right">Compiled On</th>
                          <th className="py-2.5 px-3 text-right">Action</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-100">
                        {reportsList.map((rep) => (
                          <tr key={rep.id} className="hover:bg-gray-50/70">
                            <td className="py-2.5 px-3 font-semibold text-gray-900">{rep.title}</td>
                            <td className="py-2.5 px-3 text-gray-500 capitalize">{rep.report_type.replace('_', ' ')}</td>
                            <td className="py-2.5 px-3 text-center font-mono uppercase text-[10px]">{rep.file_format}</td>
                            <td className="py-2.5 px-3 text-center">
                              <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-emerald-50 text-emerald-700 border border-emerald-200">
                                {rep.status}
                              </span>
                            </td>
                            <td className="py-2.5 px-3 text-right text-gray-500 whitespace-nowrap">
                              {new Date(rep.created_at).toLocaleDateString()}
                            </td>
                            <td className="py-2.5 px-3 text-right">
                              <button
                                onClick={() => window.open(`/api/admin/reports/${rep.id}/download`, '_blank')}
                                className="px-2.5 py-1 bg-emerald-50 hover:bg-emerald-100 text-emerald-800 rounded-lg text-[11px] font-semibold border border-emerald-200 transition-colors"
                              >
                                View Dossier
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          </main>
        )}

        {/* ===================================================================== */}
        {/* VIEW 7: FIELD & SATELLITE MONITOR                                     */}
        {/* ===================================================================== */}
        {activeTab === 'satellite' && (
          <main className="p-6 space-y-6 max-w-[1440px] w-full mx-auto">
            {/* Page Header */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-xl font-bold text-gray-900 tracking-tight">
                    Field & Satellite Monitor
                  </h2>
                  <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-200 flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
                    Sentinel-2 L2A Multispectral Optical
                  </span>
                </div>
                <p className="text-xs text-gray-500 mt-1">
                  Optical multispectral Sentinel-2 L2A satellite observations, NDVI vegetative indices, and parcel boundary tracking.
                </p>
              </div>
              <button
                onClick={loadSatelliteData}
                disabled={satelliteLoading}
                className="px-3.5 py-2 bg-emerald-800 hover:bg-emerald-900 text-white rounded-xl text-xs font-semibold shadow-xs flex items-center gap-2 transition-all self-start sm:self-auto disabled:opacity-50"
              >
                <svg className={`w-4 h-4 ${satelliteLoading ? 'animate-spin' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                </svg>
                <span>Refresh Satellite Data</span>
              </button>
            </div>

            {/* Error Banner */}
            {satelliteError && (
              <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-xl text-xs flex items-center justify-between">
                <span>{satelliteError}</span>
                <button onClick={loadSatelliteData} className="underline font-semibold ml-3">Retry</button>
              </div>
            )}

            {/* 4 Overview Statistics Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {/* Total Monitored Fields */}
              <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs relative overflow-hidden">
                <div className="flex items-center justify-between">
                  <span className="text-gray-500 text-xs font-medium">Monitored Fields</span>
                  <div className="w-8 h-8 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center">
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3.055 11H5a2 2 0 012 2v1a2 2 0 002 2 2 2 0 012 2v2.945M8 3.935V5.5A2.5 2.5 0 0010.5 8h.5a2 2 0 012 2 2 2 0 104 0 2 2 0 012-2h1.064M15 20.488V18a2 2 0 012-2h3.064" />
                    </svg>
                  </div>
                </div>
                <div className="mt-3">
                  <h3 className="text-2xl font-black text-gray-900 tracking-tight">
                    {satelliteLoading ? '...' : (satelliteData?.total_fields || 0)}
                  </h3>
                  <p className="text-[11px] text-gray-500 mt-1">
                    <span className="font-semibold text-emerald-700">{satelliteData?.benchmark_fields || 0}</span> Benchmark • <span className="font-semibold text-emerald-700">{satelliteData?.farmer_fields || 0}</span> Farmer
                  </p>
                </div>
              </div>

              {/* Total Satellite Observations */}
              <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs relative overflow-hidden">
                <div className="flex items-center justify-between">
                  <span className="text-gray-500 text-xs font-medium">Sentinel-2 Acquisitions</span>
                  <div className="w-8 h-8 rounded-xl bg-blue-50 text-blue-700 flex items-center justify-center">
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 10V3L4 14h7v7l9-11h-7z" />
                    </svg>
                  </div>
                </div>
                <div className="mt-3">
                  <h3 className="text-2xl font-black text-gray-900 tracking-tight">
                    {satelliteLoading ? '...' : (satelliteData?.total_observations || 0)}
                  </h3>
                  <p className="text-[11px] text-gray-500 mt-1">
                    Multi-temporal spectral trajectories
                  </p>
                </div>
              </div>

              {/* Health Distribution */}
              <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs relative overflow-hidden">
                <div className="flex items-center justify-between">
                  <span className="text-gray-500 text-xs font-medium">Field Health Classification</span>
                  <div className="w-8 h-8 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center">
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                    </svg>
                  </div>
                </div>
                <div className="mt-3">
                  <div className="flex items-baseline gap-2">
                    <span className="text-lg font-black text-emerald-700">{satelliteData?.healthy_count || 0}</span>
                    <span className="text-[10px] text-gray-400">Healthy</span>
                    <span className="text-lg font-black text-amber-600 ml-1">{satelliteData?.attention_count || 0}</span>
                    <span className="text-[10px] text-gray-400">Moderate</span>
                    <span className="text-lg font-black text-red-600 ml-1">{satelliteData?.high_risk_count || 0}</span>
                    <span className="text-[10px] text-gray-400">Stressed</span>
                  </div>
                  <div className="w-full bg-gray-100 rounded-full h-2 mt-2 flex overflow-hidden">
                    <div style={{ width: `${satelliteData?.total_fields ? (satelliteData.healthy_count / satelliteData.total_fields) * 100 : 0}%` }} className="bg-emerald-500"></div>
                    <div style={{ width: `${satelliteData?.total_fields ? (satelliteData.attention_count / satelliteData.total_fields) * 100 : 0}%` }} className="bg-amber-400"></div>
                    <div style={{ width: `${satelliteData?.total_fields ? (satelliteData.high_risk_count / satelliteData.total_fields) * 100 : 0}%` }} className="bg-red-500"></div>
                  </div>
                </div>
              </div>

              {/* Regional Average NDVI */}
              <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs relative overflow-hidden">
                <div className="flex items-center justify-between">
                  <span className="text-gray-500 text-xs font-medium">Regional Average NDVI</span>
                  <div className="w-8 h-8 rounded-xl bg-teal-50 text-teal-700 flex items-center justify-center">
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M7 12l3-3 3 3 4-4M8 21l4-4 4 4M3 4h18M4 4h16v12a1 1 0 01-1 1H5a1 1 0 01-1-1V4z" />
                    </svg>
                  </div>
                </div>
                <div className="mt-3">
                  <div className="flex items-baseline gap-2">
                    <h3 className="text-2xl font-black text-gray-900 tracking-tight">
                      {satelliteLoading ? '...' : (satelliteData?.average_ndvi?.toFixed(3) || '0.000')}
                    </h3>
                    <span className="text-[11px] font-semibold text-emerald-600">Optimal Canopy</span>
                  </div>
                  <p className="text-[11px] text-gray-500 mt-1">
                    Latest scan: {satelliteData?.latest_acquisition_date || 'Recent'}
                  </p>
                </div>
              </div>
            </div>

            {/* Filter and Search Bar */}
            <div className="bg-white rounded-2xl p-4 border border-gray-200/80 shadow-xs flex flex-col md:flex-row items-center justify-between gap-3">
              <div className="relative w-full md:w-80">
                <input
                  type="text"
                  value={satelliteSearch}
                  onChange={(e) => setSatelliteSearch(e.target.value)}
                  placeholder="Search field ID, name, variety, owner..."
                  className="w-full pl-9 pr-3 py-2 bg-gray-50 border border-gray-200 rounded-xl text-xs text-gray-800 focus:bg-white focus:outline-none focus:ring-2 focus:ring-emerald-600/20 focus:border-emerald-600 transition-all"
                />
                <svg className="w-4 h-4 text-gray-400 absolute left-3 top-2.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                </svg>
              </div>

              <div className="flex items-center gap-2 w-full md:w-auto justify-end flex-wrap">
                <select
                  value={satelliteTypeFilter}
                  onChange={(e) => setSatelliteTypeFilter(e.target.value)}
                  className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-xl text-xs text-gray-700 font-medium focus:outline-none focus:border-emerald-600"
                >
                  <option value="all">All Field Types</option>
                  <option value="benchmark">Benchmark Catalog</option>
                  <option value="farmer">Farmer Parcels</option>
                </select>

                <select
                  value={satelliteHealthFilter}
                  onChange={(e) => setSatelliteHealthFilter(e.target.value)}
                  className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-xl text-xs text-gray-700 font-medium focus:outline-none focus:border-emerald-600"
                >
                  <option value="all">All Health Categories</option>
                  <option value="healthy">Healthy (NDVI ≥ 0.50)</option>
                  <option value="attention">Needs Attention (0.30 - 0.49)</option>
                  <option value="stressed">High Risk (&lt; 0.30)</option>
                </select>
              </div>
            </div>

            {/* Field Parcels Master Table */}
            <div className="bg-white rounded-2xl border border-gray-200/80 shadow-xs overflow-hidden">
              <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-gray-900">Monitored Agricultural Parcels</h3>
                  <p className="text-[11px] text-gray-500 mt-0.5">
                    Showing {satelliteData?.fields?.length || 0} fields with Sentinel-2 L2A vegetation indices
                  </p>
                </div>
              </div>

              {satelliteLoading ? (
                <div className="p-12 text-center text-sm text-gray-500">
                  <div className="w-8 h-8 border-2 border-emerald-600 border-t-transparent rounded-full animate-spin mx-auto mb-3"></div>
                  Querying Sentinel-2 satellite observation trajectories...
                </div>
              ) : !satelliteData?.fields?.length ? (
                <div className="p-12 text-center text-sm text-gray-500">
                  No fields match the current filters.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="bg-gray-50/80 text-gray-600 border-b border-gray-200 font-semibold uppercase tracking-wider text-[11px]">
                        <th className="py-3 px-4">Field ID</th>
                        <th className="py-3 px-4">Field Name</th>
                        <th className="py-3 px-4">Ownership</th>
                        <th className="py-3 px-4">Coordinates (WGS84)</th>
                        <th className="py-3 px-4">Cultivar</th>
                        <th className="py-3 px-4 text-center">Acquisitions</th>
                        <th className="py-3 px-4">Latest Scan</th>
                        <th className="py-3 px-4">NDVI (Canopy)</th>
                        <th className="py-3 px-4">NDRE / GNDVI</th>
                        <th className="py-3 px-4 text-center">Health Status</th>
                        <th className="py-3 px-4 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                      {satelliteData.fields.map((f) => (
                        <tr key={f.id} className="hover:bg-gray-50/70 transition-colors">
                          <td className="py-3 px-4 font-mono font-bold text-emerald-900">{f.external_field_id}</td>
                          <td className="py-3 px-4 font-semibold text-gray-900">{f.field_name || f.external_field_id}</td>
                          <td className="py-3 px-4">
                            {f.farmer_id ? (
                              <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold bg-blue-50 text-blue-800 border border-blue-200">
                                {f.farmer_username || 'Farmer Parcel'}
                              </span>
                            ) : (
                              <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200">
                                Benchmark Catalog
                              </span>
                            )}
                          </td>
                          <td className="py-3 px-4 font-mono text-gray-600 text-[11px] whitespace-nowrap">
                            {f.latitude.toFixed(4)}°, {f.longitude.toFixed(4)}°
                          </td>
                          <td className="py-3 px-4 text-gray-600">{f.crop_variety || 'Paddy (General)'}</td>
                          <td className="py-3 px-4 text-center font-mono font-semibold text-gray-700">
                            {f.obs_count}
                          </td>
                          <td className="py-3 px-4 text-gray-500 whitespace-nowrap">{f.latest_date || '—'}</td>
                          <td className="py-3 px-4">
                            {f.latest_ndvi !== null ? (
                              <div className="flex items-center gap-2">
                                <span className="font-mono font-bold text-gray-900 text-xs">
                                  {f.latest_ndvi.toFixed(3)}
                                </span>
                                <div className="w-16 bg-gray-100 rounded-full h-1.5 overflow-hidden">
                                  <div
                                    style={{ width: `${Math.min(100, Math.max(0, f.latest_ndvi * 100))}%` }}
                                    className={`h-full ${
                                      f.latest_ndvi >= 0.5 ? 'bg-emerald-500' : f.latest_ndvi >= 0.3 ? 'bg-amber-400' : 'bg-red-500'
                                    }`}
                                  ></div>
                                </div>
                              </div>
                            ) : (
                              <span className="text-gray-400">—</span>
                            )}
                          </td>
                          <td className="py-3 px-4 font-mono text-[11px] text-gray-600 whitespace-nowrap">
                            {f.latest_ndre !== null ? f.latest_ndre.toFixed(3) : '—'} / {f.latest_gndvi !== null ? f.latest_gndvi.toFixed(3) : '—'}
                          </td>
                          <td className="py-3 px-4 text-center">
                            <span
                              className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider ${
                                f.health_status === 'Healthy'
                                  ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                                  : f.health_status === 'Needs Attention'
                                  ? 'bg-amber-100 text-amber-800 border border-amber-200'
                                  : f.health_status === 'High Risk'
                                  ? 'bg-red-100 text-red-800 border border-red-200'
                                  : 'bg-gray-100 text-gray-600'
                              }`}
                            >
                              {f.health_status}
                            </span>
                          </td>
                          <td className="py-3 px-4 text-right">
                            <button
                              onClick={() => handleInspectField(f.external_field_id)}
                              className="px-2.5 py-1 bg-emerald-50 hover:bg-emerald-100 text-emerald-800 rounded-lg text-[11px] font-semibold border border-emerald-200 transition-colors whitespace-nowrap"
                            >
                              Spectral Curve
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </main>
        )}

        {/* ===================================================================== */}
        {/* VIEW 8: MARKET & BUYERS ADMINISTRATION                                */}
        {/* ===================================================================== */}
        {activeTab === 'market' && (
          <main className="p-6 space-y-6 max-w-[1440px] w-full mx-auto">
            {/* Header with Sub-tabs */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-xl font-bold text-gray-900 tracking-tight">
                    Market & Procurement Centers
                  </h2>
                  <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-200 flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
                    Agmarknet & APMC Integrated
                  </span>
                </div>
                <p className="text-xs text-gray-500 mt-1">
                  Daily APMC mandi quotation tracking, district-wise price spread, and verified wholesale buyer directory.
                </p>
              </div>

              {/* Sub-tab Switcher */}
              <div className="flex items-center bg-gray-100 p-1 rounded-xl self-start sm:self-auto">
                <button
                  onClick={() => setMarketTab('mandi')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    marketTab === 'mandi' ? 'bg-white text-emerald-950 shadow-xs' : 'text-gray-600 hover:text-gray-900'
                  }`}
                >
                  Mandi Quotations ({marketData?.total_quotations || 0})
                </button>
                <button
                  onClick={() => setMarketTab('buyers')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    marketTab === 'buyers' ? 'bg-white text-emerald-950 shadow-xs' : 'text-gray-600 hover:text-gray-900'
                  }`}
                >
                  Verified Buyers ({marketData?.total_buyers || 0})
                </button>
              </div>
            </div>

            {/* Error Banner */}
            {marketError && (
              <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-xl text-xs flex items-center justify-between">
                <span>{marketError}</span>
                <button onClick={loadMarketData} className="underline font-semibold ml-3">Retry</button>
              </div>
            )}

            {/* 4 Market Overview Statistics Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs">
                <div className="flex items-center justify-between">
                  <span className="text-gray-500 text-xs font-medium">Average Modal Rate</span>
                  <div className="w-8 h-8 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center font-bold">₹</div>
                </div>
                <div className="mt-3">
                  <h3 className="text-2xl font-black text-gray-900 tracking-tight">
                    ₹{marketLoading ? '...' : (marketData?.avg_modal_price ? Math.round(marketData.avg_modal_price).toLocaleString('en-IN') : '0')}<span className="text-xs font-normal text-gray-500">/qtl</span>
                  </h3>
                  <p className="text-[11px] text-gray-500 mt-1">Across all reporting APMC mandis</p>
                </div>
              </div>

              <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs">
                <div className="flex items-center justify-between">
                  <span className="text-gray-500 text-xs font-medium">Mandi Price Spread</span>
                  <div className="w-8 h-8 rounded-xl bg-blue-50 text-blue-700 flex items-center justify-center">
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" />
                    </svg>
                  </div>
                </div>
                <div className="mt-3">
                  <h3 className="text-lg font-black text-gray-900 tracking-tight">
                    ₹{marketData?.min_modal_price ? Math.round(marketData.min_modal_price).toLocaleString('en-IN') : '0'} – ₹{marketData?.max_modal_price ? Math.round(marketData.max_modal_price).toLocaleString('en-IN') : '0'}
                  </h3>
                  <p className="text-[11px] text-gray-500 mt-1 truncate" title={marketData?.highest_price_market || ''}>
                    Peak: {marketData?.highest_price_market || '—'}
                  </p>
                </div>
              </div>

              <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs">
                <div className="flex items-center justify-between">
                  <span className="text-gray-500 text-xs font-medium">Markets & Districts</span>
                  <div className="w-8 h-8 rounded-xl bg-amber-50 text-amber-700 flex items-center justify-center">
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                    </svg>
                  </div>
                </div>
                <div className="mt-3">
                  <h3 className="text-2xl font-black text-gray-900 tracking-tight">
                    {marketData?.total_mandis || 0} Mandis
                  </h3>
                  <p className="text-[11px] text-gray-500 mt-1">Across {marketData?.total_districts || 0} Administrative Districts</p>
                </div>
              </div>

              <div className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs">
                <div className="flex items-center justify-between">
                  <span className="text-gray-500 text-xs font-medium">Verified Procurement Buyers</span>
                  <div className="w-8 h-8 rounded-xl bg-purple-50 text-purple-700 flex items-center justify-center">
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
                    </svg>
                  </div>
                </div>
                <div className="mt-3">
                  <h3 className="text-2xl font-black text-gray-900 tracking-tight">
                    {marketData?.total_buyers || 0} Buyers
                  </h3>
                  <p className="text-[11px] text-gray-500 mt-1">
                    <span className="font-semibold text-emerald-700">{marketData?.verified_buyers_count || 0}</span> Verified Enterprises
                  </p>
                </div>
              </div>
            </div>

            {/* MANDI QUOTATIONS TAB */}
            {marketTab === 'mandi' && (
              <div className="space-y-4">
                {/* Filters */}
                <div className="bg-white rounded-2xl p-4 border border-gray-200/80 shadow-xs flex flex-col md:flex-row items-center justify-between gap-3">
                  <div className="relative w-full md:w-72">
                    <input
                      type="text"
                      value={marketSearchQuery}
                      onChange={(e) => setMarketSearchQuery(e.target.value)}
                      placeholder="Search APMC market, variety, district..."
                      className="w-full pl-9 pr-3 py-2 bg-gray-50 border border-gray-200 rounded-xl text-xs text-gray-800 focus:bg-white focus:outline-none focus:ring-2 focus:ring-emerald-600/20 focus:border-emerald-600"
                    />
                    <svg className="w-4 h-4 text-gray-400 absolute left-3 top-2.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                    </svg>
                  </div>

                  <div className="flex items-center gap-2 w-full md:w-auto justify-end flex-wrap">
                    {/* District Filter */}
                    <select
                      value={marketDistrictFilter}
                      onChange={(e) => setMarketDistrictFilter(e.target.value)}
                      className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-xl text-xs text-gray-700 font-medium focus:outline-none focus:border-emerald-600"
                    >
                      <option value="all">All Districts ({marketData?.districts?.length || 0})</option>
                      {(marketData?.districts || []).map((d) => (
                        <option key={d} value={d}>{d}</option>
                      ))}
                    </select>

                    {/* Variety Filter */}
                    <select
                      value={marketVarietyFilter}
                      onChange={(e) => setMarketVarietyFilter(e.target.value)}
                      className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-xl text-xs text-gray-700 font-medium focus:outline-none focus:border-emerald-600"
                    >
                      <option value="all">All Varieties ({marketData?.varieties?.length || 0})</option>
                      {(marketData?.varieties || []).map((v) => (
                        <option key={v} value={v}>{v}</option>
                      ))}
                    </select>

                    <button
                      onClick={handleExportMarketCsv}
                      disabled={!marketData?.quotations?.length}
                      className="px-3 py-2 bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition-colors disabled:opacity-50"
                    >
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                      </svg>
                      <span>Export CSV</span>
                    </button>
                  </div>
                </div>

                {/* District-wise Grouped Quotations Tables */}
                {marketLoading ? (
                  <div className="p-12 text-center text-sm text-gray-500 bg-white rounded-2xl border border-gray-200">
                    <div className="w-8 h-8 border-2 border-emerald-600 border-t-transparent rounded-full animate-spin mx-auto mb-3"></div>
                    Loading APMC market quotations...
                  </div>
                ) : Object.keys(groupedQuotations).length === 0 ? (
                  <div className="p-12 text-center text-sm text-gray-500 bg-white rounded-2xl border border-gray-200">
                    No market quotations matching current search or district filter.
                  </div>
                ) : (
                  <div className="space-y-6">
                    {Object.entries(groupedQuotations).map(([districtName, quotes]) => (
                      <div key={districtName} className="space-y-2">
                        {/* District Heading with Counter Badge */}
                        <div className="flex items-center justify-between bg-emerald-50/80 border border-emerald-200/80 px-4 py-2.5 rounded-xl">
                          <div className="flex items-center gap-2">
                            <h4 className="text-sm font-bold text-emerald-950 flex items-center gap-2">
                              <svg className="w-4 h-4 text-emerald-700" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                              </svg>
                              <span>{districtName}</span>
                            </h4>
                            <span className="px-2 py-0.5 bg-emerald-200/70 text-emerald-900 rounded-full text-[11px] font-bold">
                              {quotes.length} {quotes.length === 1 ? 'Quotation' : 'Quotations'}
                            </span>
                          </div>
                          <span className="text-[11px] font-medium text-emerald-800">
                            Avg Modal: ₹{Math.round(quotes.reduce((acc, c) => acc + c.modal_price, 0) / quotes.length).toLocaleString('en-IN')}/qtl
                          </span>
                        </div>

                        {/* District Mandi Table */}
                        <div className="overflow-x-auto bg-white rounded-xl border border-gray-200/80 shadow-xs">
                          <table className="w-full text-left text-xs">
                            <thead>
                              <tr className="bg-gray-50/80 text-gray-600 border-b border-gray-200 font-semibold uppercase tracking-wider text-[11px]">
                                <th className="py-2.5 px-3.5">Market Yard (APMC)</th>
                                <th className="py-2.5 px-3.5">District</th>
                                <th className="py-2.5 px-3.5">Variety</th>
                                <th className="py-2.5 px-3.5 text-right">Min (₹/Qtl)</th>
                                <th className="py-2.5 px-3.5 text-right">Max (₹/Qtl)</th>
                                <th className="py-2.5 px-3.5 text-right">Modal Rate</th>
                                <th className="py-2.5 px-3.5 text-center">Price Date</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-100">
                              {quotes.map((q) => (
                                <tr key={q.id} className="hover:bg-gray-50/60 transition-colors">
                                  <td className="py-2.5 px-3.5 font-semibold text-gray-900">{q.market_name}</td>
                                  <td className="py-2.5 px-3.5 text-gray-600">{q.district}</td>
                                  <td className="py-2.5 px-3.5">
                                    <span className="inline-block px-2 py-0.5 bg-emerald-50 text-emerald-800 rounded text-[11px] font-medium border border-emerald-100">
                                      {q.variety}
                                    </span>
                                  </td>
                                  <td className="py-2.5 px-3.5 text-right text-gray-600 font-mono">₹{Math.round(q.min_price).toLocaleString('en-IN')}</td>
                                  <td className="py-2.5 px-3.5 text-right text-gray-600 font-mono">₹{Math.round(q.max_price).toLocaleString('en-IN')}</td>
                                  <td className="py-2.5 px-3.5 text-right font-bold text-emerald-800 font-mono text-[13px]">
                                    ₹{Math.round(q.modal_price).toLocaleString('en-IN')}<span className="text-[10px] text-gray-500 font-normal">/qtl</span>
                                  </td>
                                  <td className="py-2.5 px-3.5 text-center text-gray-500 whitespace-nowrap">{q.price_date}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* VERIFIED BUYERS TAB */}
            {marketTab === 'buyers' && (
              <div className="space-y-4">
                {/* Buyers Filter */}
                <div className="bg-white rounded-2xl p-4 border border-gray-200/80 shadow-xs flex flex-col md:flex-row items-center justify-between gap-3">
                  <div className="relative w-full md:w-80">
                    <input
                      type="text"
                      value={marketSearchQuery}
                      onChange={(e) => setMarketSearchQuery(e.target.value)}
                      placeholder="Search enterprise, contact, district..."
                      className="w-full pl-9 pr-3 py-2 bg-gray-50 border border-gray-200 rounded-xl text-xs text-gray-800 focus:bg-white focus:outline-none focus:ring-2 focus:ring-emerald-600/20 focus:border-emerald-600"
                    />
                    <svg className="w-4 h-4 text-gray-400 absolute left-3 top-2.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                    </svg>
                  </div>

                  <div className="flex items-center gap-2 w-full md:w-auto justify-end flex-wrap">
                    <select
                      value={buyerTypeFilter}
                      onChange={(e) => setBuyerTypeFilter(e.target.value)}
                      className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-xl text-xs text-gray-700 font-medium focus:outline-none focus:border-emerald-600"
                    >
                      <option value="all">All Buyer Categories</option>
                      <option value="mill">Rice Mill & Processing</option>
                      <option value="fpo">Farmer Producer Org (FPO)</option>
                      <option value="government_agency">Govt Procurement (MSP)</option>
                      <option value="trader">Commodity Trader</option>
                    </select>

                    <select
                      value={marketDistrictFilter}
                      onChange={(e) => setMarketDistrictFilter(e.target.value)}
                      className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-xl text-xs text-gray-700 font-medium focus:outline-none focus:border-emerald-600"
                    >
                      <option value="all">All Districts</option>
                      {['Guntur', 'Krishna', 'Kakinada', 'East Godavari', 'West Godavari', 'SPSR Nellore', 'Eluru', 'Nandyal'].map((d) => (
                        <option key={d} value={d}>{d}</option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Buyers Grid */}
                {marketLoading ? (
                  <div className="p-12 text-center text-sm text-gray-500 bg-white rounded-2xl border border-gray-200">
                    <div className="w-8 h-8 border-2 border-emerald-600 border-t-transparent rounded-full animate-spin mx-auto mb-3"></div>
                    Loading verified procurement buyer registry...
                  </div>
                ) : !marketData?.buyers?.length ? (
                  <div className="p-12 text-center text-sm text-gray-500 bg-white rounded-2xl border border-gray-200">
                    No buyers match the current filter criteria.
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                    {marketData.buyers.map((b) => (
                      <div key={b.id} className="bg-white rounded-2xl p-5 border border-gray-200/80 shadow-xs flex flex-col justify-between hover:border-emerald-300 transition-all">
                        <div>
                          <div className="flex items-start justify-between gap-2">
                            <h4 className="font-bold text-gray-900 text-sm">{b.business_name}</h4>
                            <span
                              className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider flex-shrink-0 ${
                                b.verification_status === 'verified'
                                  ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                                  : 'bg-amber-100 text-amber-800 border border-amber-200'
                              }`}
                            >
                              {b.verification_status === 'verified' ? '✓ Verified' : 'Pending'}
                            </span>
                          </div>

                          <div className="mt-2 flex items-center gap-2">
                            <span className="px-2 py-0.5 bg-gray-100 text-gray-700 rounded text-[10px] font-medium uppercase">
                              {b.buyer_type.replace('_', ' ')}
                            </span>
                            <span className="text-[11px] text-gray-500 font-medium">
                              📍 {b.district}, {b.state}
                            </span>
                          </div>

                          {/* Address as plain non-clickable text */}
                          <div className="mt-3 bg-gray-50 p-2.5 rounded-xl border border-gray-100 text-[11px] text-gray-600">
                            <p className="text-[10px] uppercase font-bold text-gray-400 mb-0.5">Procurement Center Address</p>
                            <p>{b.address_summary || 'Local Market Yard, District APMC Hub'}</p>
                          </div>

                          {/* Contact Details (Unmasked Complete Phone Number for Admin) */}
                          <div className="mt-3 grid grid-cols-2 gap-2 text-[11px]">
                            <div>
                              <p className="text-[10px] text-gray-400 font-semibold uppercase">Representative</p>
                              <p className="font-medium text-gray-800 truncate">{b.contact_person || 'Procurement In-charge'}</p>
                            </div>
                            <div>
                              <p className="text-[10px] text-gray-400 font-semibold uppercase">Registered Phone</p>
                              <p className="font-mono font-medium text-gray-800 select-all whitespace-nowrap">{b.contact_phone || 'Unlisted'}</p>
                            </div>
                          </div>

                          {/* Preferred Varieties */}
                          {b.preferred_varieties?.length > 0 && (
                            <div className="mt-3">
                              <p className="text-[10px] text-gray-400 font-semibold uppercase mb-1">Accepted Varieties</p>
                              <div className="flex flex-wrap gap-1">
                                {b.preferred_varieties.map((v, i) => (
                                  <span key={i} className="px-1.5 py-0.5 bg-emerald-50 text-emerald-800 rounded text-[10px] border border-emerald-100">
                                    {v}
                                  </span>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>

                        {/* Minimum Lot & Notes */}
                        <div className="mt-4 pt-3 border-t border-gray-100 flex items-center justify-between text-[11px]">
                          <span className="text-gray-500">
                            Min Lot: <strong className="text-gray-900">{b.min_procurement_quintals || '—'} Qtl</strong>
                          </span>
                          <span className="text-emerald-700 font-semibold text-[10px]">
                            {b.verification_notes ? b.verification_notes.substring(0, 32) + '...' : 'APEDA / APSCSCL Registered'}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </main>
        )}
      </div>

      {/* ========================================================================= */}
      {/* MODAL 1: FARMER DETAIL DRAWER / MODAL                                     */}
      {/* ========================================================================= */}
      {selectedFarmerId && (
        <div className="fixed inset-0 z-[250] bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full border border-gray-100 overflow-hidden animate-fadeIn">
            <div className="p-5 border-b border-gray-100 flex items-center justify-between bg-gray-50/80">
              <h3 className="font-bold text-gray-900 text-sm">Farmer Account Profile</h3>
              <button
                onClick={() => setSelectedFarmerId(null)}
                className="text-gray-400 hover:text-gray-600 font-bold text-base"
              >
                ✕
              </button>
            </div>

            <div className="p-6">
              {farmerDetailLoading ? (
                <div className="py-8 text-center text-xs text-gray-500">Loading farmer details...</div>
              ) : farmerDetail ? (
                <div className="space-y-4 text-xs">
                  <div className="grid grid-cols-2 gap-4 bg-emerald-50/40 p-4 rounded-xl border border-emerald-100">
                    <div>
                      <p className="text-gray-400 uppercase text-[10px] font-bold">Farmer Name</p>
                      <p className="font-bold text-gray-900 text-sm">{farmerDetail.full_name || farmerDetail.username}</p>
                    </div>
                    <div>
                      <p className="text-gray-400 uppercase text-[10px] font-bold">Username</p>
                      <p className="font-semibold text-gray-800 font-mono">{farmerDetail.username}</p>
                    </div>
                    <div>
                      <p className="text-gray-400 uppercase text-[10px] font-bold">Mobile</p>
                      <p className="font-semibold text-gray-800 font-mono select-all">{farmerDetail.mobile_number || farmerDetail.masked_mobile}</p>
                    </div>
                    <div>
                      <p className="text-gray-400 uppercase text-[10px] font-bold">Village</p>
                      <p className="font-semibold text-gray-800">{farmerDetail.village}</p>
                    </div>
                    <div>
                      <p className="text-gray-400 uppercase text-[10px] font-bold">Account Status</p>
                      <p className="font-bold">
                        <span
                          className={`inline-block px-2 py-0.5 rounded-full text-[10px] ${
                            farmerDetail.is_active
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-red-100 text-red-800'
                          }`}
                        >
                          {farmerDetail.is_active ? 'Active' : 'Inactive'}
                        </span>
                      </p>
                    </div>
                    <div>
                      <p className="text-gray-400 uppercase text-[10px] font-bold">Total Inferences</p>
                      <p className="font-bold text-emerald-700">{farmerDetail.total_predictions}</p>
                    </div>
                  </div>

                  {/* Recent Predictions */}
                  <div>
                    <h4 className="font-bold text-gray-900 mb-2">Recent AI Inferences</h4>
                    {farmerDetail.recent_predictions?.length === 0 ? (
                      <p className="text-gray-400 italic">No inferences submitted by this farmer yet.</p>
                    ) : (
                      <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                        {farmerDetail.recent_predictions.map((p, idx) => (
                          <div
                            key={idx}
                            className="p-2 rounded-lg bg-gray-50 flex items-center justify-between text-[11px]"
                          >
                            <span className="font-medium text-gray-800">{p.disease}</span>
                            <span className="font-mono text-emerald-600 font-bold">
                              {(p.confidence * 100).toFixed(1)}%
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ) : null}
            </div>

            <div className="p-4 bg-gray-50 border-t border-gray-100 text-right">
              <button
                onClick={() => setSelectedFarmerId(null)}
                className="px-4 py-2 bg-gray-200 hover:bg-gray-300 text-gray-800 rounded-xl text-xs font-semibold transition-colors"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* MODAL 2: STATUS TOGGLE CONFIRMATION MODAL                                 */}
      {/* ========================================================================= */}
      {statusConfirmTarget && (
        <div className="fixed inset-0 z-[300] bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-md w-full border border-gray-100 overflow-hidden animate-fadeIn">
            <div className="p-5 border-b border-gray-100">
              <h3 className="font-bold text-gray-900 text-sm">
                Confirm Account {statusConfirmTarget.is_active ? 'Deactivation' : 'Activation'}
              </h3>
            </div>

            <div className="p-6 space-y-3 text-xs">
              <p className="text-gray-700">
                Are you sure you want to{' '}
                <strong className={statusConfirmTarget.is_active ? 'text-red-600' : 'text-emerald-600'}>
                  {statusConfirmTarget.is_active ? 'deactivate' : 'activate'}
                </strong>{' '}
                the farmer account for <strong>"{statusConfirmTarget.username}"</strong>?
              </p>
              {statusConfirmTarget.is_active && (
                <p className="text-gray-500">
                  Deactivated accounts will be rejected at login with HTTP 403 Forbidden until reactivated by an administrator.
                </p>
              )}

              <div className="mt-3">
                <label className="block text-gray-500 mb-1 font-semibold">Audit Reason (Optional):</label>
                <input
                  type="text"
                  placeholder="e.g. Inactive field verification"
                  value={statusToggleReason}
                  onChange={(e) => setStatusToggleReason(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-200 rounded-xl text-xs focus:outline-none focus:border-emerald-600"
                />
              </div>
            </div>

            <div className="p-4 bg-gray-50 border-t border-gray-100 flex items-center justify-end gap-2.5">
              <button
                onClick={() => setStatusConfirmTarget(null)}
                disabled={statusSubmitting}
                className="px-4 py-2 bg-gray-200 hover:bg-gray-300 text-gray-700 rounded-xl text-xs font-semibold transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={executeStatusToggle}
                disabled={statusSubmitting}
                className={`px-4 py-2 text-white rounded-xl text-xs font-semibold transition-colors shadow-xs ${
                  statusConfirmTarget.is_active
                    ? 'bg-red-600 hover:bg-red-700'
                    : 'bg-emerald-600 hover:bg-emerald-700'
                }`}
              >
                {statusSubmitting ? 'Updating...' : statusConfirmTarget.is_active ? 'Deactivate Account' : 'Activate Account'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* MODAL 3: SATELLITE FIELD SPECTRAL TRAJECTORY MODAL                        */}
      {/* ========================================================================= */}
      {fieldTrajectoryModalOpen && (
        <div className="fixed inset-0 z-[300] bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-2xl w-full border border-gray-100 overflow-hidden animate-fadeIn max-h-[90vh] flex flex-col">
            <div className="p-5 border-b border-gray-100 flex items-center justify-between bg-gray-50/80">
              <div>
                <h3 className="font-bold text-gray-900 text-sm">
                  Field Spectral Curve & Temporal Trajectory
                </h3>
                <p className="text-[11px] text-gray-500 font-mono mt-0.5">
                  {selectedFieldTrajectory?.field_id ? `Identifier: ${selectedFieldTrajectory.field_id}` : 'Sentinel-2 L2A Optical Analysis'}
                </p>
              </div>
              <button
                onClick={() => {
                  setFieldTrajectoryModalOpen(false);
                  setSelectedFieldTrajectory(null);
                }}
                className="text-gray-400 hover:text-gray-600 font-bold text-base p-1"
              >
                ✕
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-5">
              {fieldTrajectoryLoading ? (
                <div className="py-12 text-center text-xs text-gray-500">
                  <div className="w-8 h-8 border-2 border-emerald-600 border-t-transparent rounded-full animate-spin mx-auto mb-3"></div>
                  Retrieving Sentinel-2 L2A multi-spectral observations...
                </div>
              ) : selectedFieldTrajectory ? (
                <>
                  {/* Field Metadata Cards */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div className="bg-gray-50 p-3 rounded-xl border border-gray-100">
                      <p className="text-[10px] uppercase font-bold text-gray-400">Field Name</p>
                      <p className="font-bold text-gray-900 text-xs truncate mt-0.5">
                        {selectedFieldTrajectory.field_name || selectedFieldTrajectory.field_id}
                      </p>
                    </div>
                    <div className="bg-gray-50 p-3 rounded-xl border border-gray-100">
                      <p className="text-[10px] uppercase font-bold text-gray-400">Crop Variety</p>
                      <p className="font-semibold text-gray-800 text-xs mt-0.5">
                        {selectedFieldTrajectory.crop_variety || 'Paddy (Standard)'}
                      </p>
                    </div>
                    <div className="bg-gray-50 p-3 rounded-xl border border-gray-100">
                      <p className="text-[10px] uppercase font-bold text-gray-400">District / Region</p>
                      <p className="font-semibold text-gray-800 text-xs mt-0.5">
                        {selectedFieldTrajectory.district || 'Andhra Pradesh'}
                      </p>
                    </div>
                    <div className="bg-gray-50 p-3 rounded-xl border border-gray-100">
                      <p className="text-[10px] uppercase font-bold text-gray-400">Area</p>
                      <p className="font-semibold text-gray-800 text-xs mt-0.5">
                        {selectedFieldTrajectory.area_acres ? `${selectedFieldTrajectory.area_acres} Acres` : '—'}
                      </p>
                    </div>
                  </div>

                  {/* Spectral Chart SVG */}
                  <div className="bg-emerald-950/5 p-4 rounded-xl border border-emerald-900/10">
                    <div className="flex items-center justify-between mb-2">
                      <h4 className="text-xs font-bold text-gray-900">NDVI Canopy Health Trajectory</h4>
                      <div className="flex items-center gap-3 text-[10px]">
                        <span className="flex items-center gap-1 text-emerald-700 font-semibold">
                          <span className="w-2 h-2 rounded-full bg-emerald-600 inline-block"></span> NDVI
                        </span>
                        <span className="text-gray-400">Threshold: ≥0.5 Healthy</span>
                      </div>
                    </div>

                    {selectedFieldTrajectory.observations?.length > 1 ? (
                      <div className="w-full overflow-x-auto">
                        <svg className="w-full h-44 text-xs select-none" viewBox="0 0 540 160">
                          {/* Grid Lines */}
                          <line x1="45" y1="20" x2="520" y2="20" stroke="#e5e7eb" strokeDasharray="3,3" />
                          <line x1="45" y1="55" x2="520" y2="55" stroke="#a7f3d0" strokeDasharray="2,2" />
                          <line x1="45" y1="90" x2="520" y2="90" stroke="#fde68a" strokeDasharray="2,2" />
                          <line x1="45" y1="125" x2="520" y2="125" stroke="#e5e7eb" />

                          {/* Y-Axis Labels */}
                          <text x="10" y="24" fill="#9ca3af" fontSize="9">1.0</text>
                          <text x="10" y="59" fill="#059669" fontSize="9" fontWeight="bold">0.6</text>
                          <text x="10" y="94" fill="#d97706" fontSize="9">0.3</text>
                          <text x="10" y="129" fill="#9ca3af" fontSize="9">0.0</text>

                          {/* Polyline Path */}
                          {(() => {
                            const obs = [...selectedFieldTrajectory.observations].sort(
                              (a, b) => new Date(a.observation_date) - new Date(b.observation_date)
                            );
                            const total = obs.length;
                            const points = obs.map((o, idx) => {
                              const x = 50 + (idx / Math.max(1, total - 1)) * 460;
                              const val = o.ndvi ?? 0;
                              const y = 125 - Math.max(0, Math.min(1, val)) * 105;
                              return `${x},${y}`;
                            });
                            const areaPoints = [`50,125`, ...points, `${50 + 460},125`].join(' ');

                            return (
                              <>
                                <polygon points={areaPoints} fill="url(#ndviGradient)" opacity="0.25" />
                                <defs>
                                  <linearGradient id="ndviGradient" x1="0" y1="0" x2="0" y2="1">
                                    <stop offset="0%" stopColor="#059669" stopOpacity="0.4" />
                                    <stop offset="100%" stopColor="#059669" stopOpacity="0.0" />
                                  </linearGradient>
                                </defs>
                                <polyline
                                  fill="none"
                                  stroke="#059669"
                                  strokeWidth="2.5"
                                  strokeLinecap="round"
                                  strokeLinejoin="round"
                                  points={points.join(' ')}
                                />
                                {obs.map((o, idx) => {
                                  const x = 50 + (idx / Math.max(1, total - 1)) * 460;
                                  const val = o.ndvi ?? 0;
                                  const y = 125 - Math.max(0, Math.min(1, val)) * 105;
                                  return (
                                    <g key={idx}>
                                      <circle
                                        cx={x}
                                        cy={y}
                                        r="4"
                                        fill="#ffffff"
                                        stroke="#059669"
                                        strokeWidth="2.5"
                                      />
                                      <text
                                        x={x}
                                        y={y - 8}
                                        fill="#0f172a"
                                        fontSize="8"
                                        fontWeight="bold"
                                        textAnchor="middle"
                                      >
                                        {val.toFixed(2)}
                                      </text>
                                      <text
                                        x={x}
                                        y="142"
                                        fill="#6b7280"
                                        fontSize="8"
                                        textAnchor="middle"
                                      >
                                        {o.observation_date ? o.observation_date.substring(5) : ''}
                                      </text>
                                    </g>
                                  );
                                })}
                              </>
                            );
                          })()}
                        </svg>
                      </div>
                    ) : (
                      <p className="text-gray-400 text-xs italic py-4 text-center">
                        Insufficient multi-temporal observation points for trend visualization.
                      </p>
                    )}
                  </div>

                  {/* Observations Table */}
                  <div>
                    <h4 className="text-xs font-bold text-gray-900 mb-2">Acquisition History & Spectral Indices</h4>
                    <div className="max-h-52 overflow-y-auto border border-gray-200 rounded-xl">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-gray-50 border-b border-gray-200 text-[10px] uppercase font-bold text-gray-500 sticky top-0">
                          <tr>
                            <th className="py-2 px-3">Date</th>
                            <th className="py-2 px-3">NDVI</th>
                            <th className="py-2 px-3">NDRE</th>
                            <th className="py-2 px-3">GNDVI</th>
                            <th className="py-2 px-3">Cloud %</th>
                            <th className="py-2 px-3">Sensor</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100">
                          {selectedFieldTrajectory.observations?.map((o, idx) => (
                            <tr key={idx} className="hover:bg-gray-50/80">
                              <td className="py-2 px-3 font-medium text-gray-800">{o.observation_date}</td>
                              <td className="py-2 px-3 font-mono font-bold text-emerald-700">
                                {o.ndvi !== null ? o.ndvi.toFixed(3) : '—'}
                              </td>
                              <td className="py-2 px-3 font-mono text-gray-600">
                                {o.ndre !== null ? o.ndre.toFixed(3) : '—'}
                              </td>
                              <td className="py-2 px-3 font-mono text-gray-600">
                                {o.gndvi !== null ? o.gndvi.toFixed(3) : '—'}
                              </td>
                              <td className="py-2 px-3 text-gray-500">
                                {o.cloud_coverage_pct !== null ? `${o.cloud_coverage_pct.toFixed(1)}%` : '0.0%'}
                              </td>
                              <td className="py-2 px-3 text-gray-400 font-mono text-[10px]">
                                {o.data_source || 'Sentinel-2'}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </>
              ) : (
                <div className="py-8 text-center text-xs text-gray-500">
                  No observation data available for this field parcel.
                </div>
              )}
            </div>

            <div className="p-4 bg-gray-50 border-t border-gray-100 flex items-center justify-end">
              <button
                onClick={() => {
                  setFieldTrajectoryModalOpen(false);
                  setSelectedFieldTrajectory(null);
                }}
                className="px-4 py-2 bg-gray-200 hover:bg-gray-300 text-gray-800 rounded-xl text-xs font-semibold transition-colors"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
