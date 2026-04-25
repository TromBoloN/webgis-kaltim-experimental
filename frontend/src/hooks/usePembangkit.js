import { useEffect, useState } from "react";
import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

export default function usePembangkit() {
  const [pembangkit, setPembangkit] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        setError(null);

        const response = await axios.get(`${API_BASE_URL}/api/pembangkit`);

        if (Array.isArray(response.data)) {
          setPembangkit(response.data);
          return;
        }

        if (Array.isArray(response.data?.data)) {
          setPembangkit(response.data.data);
          return;
        }

        setPembangkit([]);
      } catch (err) {
        setError(err);
        setPembangkit([]);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, []);

  return { pembangkit, loading, error };
}
