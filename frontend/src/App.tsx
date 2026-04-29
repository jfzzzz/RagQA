import { Routes, Route } from 'react-router-dom';
import MainLayout from './components/Layout/MainLayout';
import Home from './pages/Home';
import KnowledgeBases from './pages/KnowledgeBases';
import KBDetail from './pages/KnowledgeBases/Detail';
import Chat from './pages/Chat';
import RetrievalDebug from './pages/RetrievalDebug';
import Settings from './pages/Settings';

function App() {
  return (
    <Routes>
      <Route path="/" element={<MainLayout />}>
        <Route index element={<Home />} />
        <Route path="knowledge-bases" element={<KnowledgeBases />} />
        <Route path="knowledge-bases/:id" element={<KBDetail />} />
        <Route path="chat" element={<Chat />} />
        <Route path="debug/retrieval" element={<RetrievalDebug />} />
        <Route path="settings" element={<Settings />} />
      </Route>
    </Routes>
  );
}

export default App;
