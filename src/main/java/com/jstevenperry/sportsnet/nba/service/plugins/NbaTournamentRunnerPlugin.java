package com.jstevenperry.sportsnet.nba.service.plugins;

import com.jstevenperry.sportsnet.framework.model.TeamCoordinate;
import com.jstevenperry.sportsnet.framework.persistence.SeasonDataDao;
import com.jstevenperry.sportsnet.framework.service.AbstractNetworkRunnerPlugin;
import com.jstevenperry.sportsnet.nba.config.NbaNetworkUtils;
import com.jstevenperry.sportsnet.nba.model.NbaSeasonData;

import java.util.Map;

public abstract class NbaTournamentRunnerPlugin extends AbstractNetworkRunnerPlugin<NbaSeasonData> {
    public NbaTournamentRunnerPlugin(final SeasonDataDao<NbaSeasonData> seasonDataDao) {
        super(seasonDataDao);
    }

    @Override
    public String getTournamentResultsTemplateFileName() {
        return "playoff-results-template.csv";
    }

    @Override
    public String getNetworkType() {
        return NbaNetworkUtils.NETWORK_TYPE;
    }

    @Override
    public String getTournamentTemplateFileName() {
        return "playoff-matchups-template-nba.txt";
    }

    @Override
    public Map<TeamCoordinate, NbaSeasonData> buildTeamCoordinateSeasonDataMap() {
        throw new UnsupportedOperationException("buildTeamCoordinateSeasonDataMap(): Method should be implemented by subclass!");
    }
}
