import { useEffect, useState } from 'react';
import { todayInHouston } from '../../utils/templates/AutoRepairHoursUtility.js';

/** Today's day of the week, known only once the page is in a browser. */
export function useAutoRepairToday() {
  const [today, setToday] = useState(null);
  useEffect(() => setToday(todayInHouston()), []);
  return today;
}
