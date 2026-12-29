// Post-trial diagnostic only. No money transfers or executable contracts.
// Require the original conservation failure, then inspect the utility tree.
import vegas.frontend.ParserKt;
import vegas.frontend.MacroInlinerKt;
import vegas.frontend.ToIRKt;
import vegas.TypeCheckerKt;
import vegas.backend.gambit.FromIRKt;

class ScoreTree {
    public static void main(String[] args) {
        var input = ParserKt.parseFile(args[0]);
        TypeCheckerKt.typeCheck(input);
        var game = ToIRKt.compileToIR(MacroInlinerKt.inlineMacros(input));
        try {
            FromIRKt.verifyConservation(game);
        } catch (Exception error) {
            if (!error.getMessage().startsWith("Pot conservation violation")) throw error;
            System.out.print(FromIRKt.generateExtensiveFormGame(game, true, true));
            return;
        }
        throw new IllegalArgumentException("Expected an unfunded trial 11 example");
    }
}
