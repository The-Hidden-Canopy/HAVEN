"""Local-only source contract for the native HAVEN update pill."""
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]/'native/Haven.Desktop'

class AppUpdateSurface(unittest.TestCase):
    def test_topbar_hidden_and_explicit_review(self):
        root=ET.parse(ROOT/'MainWindow.xaml').getroot()
        pill=next(e for e in root.iter() if e.attrib.get('{http://schemas.microsoft.com/winfx/2006/xaml}Name')=='AppUpdatePill')
        self.assertEqual(pill.attrib['Visibility'],'Collapsed')
        self.assertEqual(pill.attrib['Click'],'OnAppUpdatePillClicked')
        code=(ROOT/'MainWindow.Updates.cs').read_text(encoding='utf8')
        self.assertIn('new("haven", "windows-x64")',code)
        self.assertIn('RequestReview(DateTimeOffset.UtcNow, _displayedUpdate)',code)
        self.assertIn('Visibility.Collapsed',code)
        self.assertIn('StartAppUpdateUi();',(ROOT/'MainWindow.xaml.cs').read_text(encoding='utf8'))
    def test_contract_never_launches_process_or_fetches(self):
        source=(ROOT/'Services/AppUpdateStatus.cs').read_text(encoding='utf8')
        self.assertIn('ReadVerifiedLocalSnapshot',source)
        self.assertIn('RequestApprovedManagerReview(current)',source)
        for prohibited in ('Process.Start','HttpClient','WebRequest','System.Net','File.Read'):
            self.assertNotIn(prohibited,source)

if __name__=='__main__':unittest.main()
