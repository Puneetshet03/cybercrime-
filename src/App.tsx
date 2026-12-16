import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import AppLayout from './layouts/AppLayout';
import Dashboard from './pages/Dashboard';
import Forecast from './pages/Forecast';
import Simulator from './pages/Simulator';
import {
  Categories,
  RiskMap,
  Intelligence,
  Dataset,
  Prevention,
  Reports,
  About,
} from './pages/GenericPages';
import { Landing, Login, Signup } from './pages/Auth';
import { AuthProvider, useAuth } from './context/AuthContext';

function ProtectedWorkspace() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="loading-screen" style={{ minHeight: '100vh' }}>
        <div className="loader" />
        Checking authentication…
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <AppLayout />;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Signup />} />
          <Route element={<ProtectedWorkspace />}>
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/forecast" element={<Forecast />} />
            <Route path="/categories" element={<Categories />} />
            <Route path="/map" element={<RiskMap />} />
            <Route path="/intelligence" element={<Intelligence />} />
            <Route path="/simulator" element={<Simulator />} />
            <Route path="/dataset" element={<Dataset />} />
            <Route path="/prevention" element={<Prevention />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/about" element={<About />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
