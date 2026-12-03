import 'package:flutter_test/flutter_test.dart';
import 'package:citizen_app/main.dart';

void main() {
  testWidgets('HydraMindApp renders dashboard shell', (WidgetTester tester) async {
    await tester.pumpWidget(const HydraMindApp());
    expect(find.text('HydraMind'), findsOneWidget);
    expect(find.textContaining('RISK'), findsWidgets);
  });
}
